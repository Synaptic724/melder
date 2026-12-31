<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: Meld

**Signed off:** Not yet. This is a draft.

The nine modules and nine classes of story #439, as they are today, at source 0.2.8346. A canvas says what an object
does, why it was built like that, who relies on it, and what looks odd. It changes nothing, and it promises nothing.
What the part has to do stands in its design patch, which is a draft: `component_design_patch_meld.md`, in
`439_meld`.

- **Read by** melder_architect on 2026-12-25, at commit 861c88588: every module to its end, the public calls that
  lead into them, the names of their tests, and the closed tickets for the reasons. The architect ran nothing. Where
  a line comes from a run, it says so. The generated code that builds an object belongs to SpellCompiler (#444), and
  was only read where a meld's answer depends on it.
- **A reason** is a decision of the owner with its day, or the fault that something prevents. A D-number stands in
  `../design/decisions/INDEX.md`. An epic, a story or a task without a number is a file in
  `context_compass/tickets/`.
- **What looks odd** has a number that never changes, so that a ticket can name it.
- **The words:** the *plan* of a spell is the code that Melder makes to build its object, and its *creation context*
  holds that code. A meld is *warm* when the plan is ready. A spell is melded *itself* when somebody asks for it,
  and is *built for another one* when a constructor needs it. A Book *owes a check* after a change, until the next
  meld or a call has checked it.
- **The context docs** have the rest: "Meld Resolution Runtime", "SpellMap Descriptor", "SpellContract Descriptor",
  "Meld Execution Flow" and "Meld Runtime Gating" in `../src_components.md`.

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `Meld` | Finds the spell, decides whether it may run, runs a check that is owed, and hands over to the plan | 1 to 12 |
| `ConduitMeld` | The way in through a conduit | 13 and 14 |
| `SpellSpaceMeld` | The way in through a spell space | 14 |
| `SpellMap` | Says in a constructor which spell is wanted, in its own world | nothing |
| `SpellContract` | Says in a constructor that the spell comes later, from another conduit | nothing |
| `CreationContext` | Holds the finished plan of one spell, and runs it | 15 |
| `CreationContextBuilder` | Puts a creation context together | nothing |
| `CreationContextFactory` | Makes sure that each spell has one creation context, whoever asks first | 16 |
| `CreationContextRebuild` | Holds up one spell while its plan is replaced | 17 and 18 |

**New finds:** 1, 4, 5, 7, 8, 9, 11 and 15. **With a ticket:** 2 (#408), 3 (#297), 6 (#342), 13 (#413), 16 (#392),
17 (#295), and 18 (#392 and #410). **Known before, without a ticket:** 10, 12 and 14.

## The objects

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
  13. **A clear error only comes in some cases** (#413). When a spell for a spell space is melded through a conduit,
      the error says so only while nothing else is built on that spell. Otherwise it's an internal one. *Run by
      melder_0 on 2026-12-24.*
      *Repaired in 0.2.8363 (added 2026-12-29).*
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
