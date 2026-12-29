<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: Spellbook

- **Signed off:** By the owner on 2026-12-28, as at commit b2b26cfc0 (#440): binding, conjure and late binds,
  cleanup, and lookups and settings, with what isn't kept today. Not part of it: what is kept for later, what looks
  odd, and the open questions.
- **Worked in:** 2026-12-29, the entry and the checks of what is signed, going by 393b7000b (0.2.8363).
- **Comes from:** Its canvas is `canvases/spellbook.md`, and the numbers below that begin with "canvas" are from
  there.
- **Builds on:** Nothing.
- **What is built:** Most of it is there already. A line that the code doesn't keep today says so, with its ticket.

## The entry and its checks

Worked in on 2026-12-29: they stand in `src_components_design.md` and `tests_components_design.md`, and count
there. What is open or kept for later waits below.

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
      with the finished plans doesn't (#464). *From reading, not run.* *Repaired in 0.2.8361.*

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

## Its checks that wait

They go with what is open or kept for later.

For **"a Book ends with its root"** (*proposed*), *open*:

11. End a Book whose root still lives. It's refused, and the root goes on melding. *Today*, the Book ends, and the
    next meld of the root fails with an internal error (run on 2026-12-24, #398).

For **the settings**, *open* until the owner has answered:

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
