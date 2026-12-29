<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: SpellCompiler

- **Signed off:** Not yet, except the line on plans from earlier runs (the owner, 2026-12-29, #464).
- **Worked in:** 2026-12-29, the line on plans from earlier runs, into `src_components_design.md` and
  `tests_components_design.md`, going by fd06baf08 and 29cfd1b25 (0.2.8361).
- **Comes from:** The README, the docs, the owner's decisions, and what was run on the tickets. It has no canvas
  yet.
- **Builds on:** Nothing.
- **What is built:** Most of it is there already. A line that the code doesn't keep today says so, with its ticket.

## The entry, for a part that has none

- **Job:** Works out what a spell needs, checks the graph, and prepares how an object is built. It never builds one,
  and it doesn't decide who may meld.
- **Promises:**
  - A constructor gets what its annotations ask for, as `constructor_parameters.md` says (*recovered*).
  - A class annotation gets the class that it names, or another version of the same index. When only a different
    class of that name is bound, the meld raises, and says so (D53). *Not built yet:* #408.
  - An annotation means what it means where the constructor is written: in its class, and in that class's module.
    That holds for an inherited constructor and for `__new__`, too (*proposed*). *Not built yet:* #390.
  - What is unclear is refused, and the report names every candidate and the way out (D8, D9).
  - What is missing waits as an input, and the meld names it (D9).
  - A `SpellContract` without a provider is a missing input like any other: the `override` of a meld can hand
    its value over, also on the class itself. The contract is answered by the Spellbook of the class that is
    melded. While nothing fills it, a meld that needs it raises before anything is built, and names the class,
    the parameter and the contract (the owner, 2026-12-29, D83). Built in 0.2.8367 (#532).
- **What people see:** At conjure, a report that names the spell, the parameter and what to write, and there is no
  conduit (D5). At a late bind, the same report. The spell stays bound, and can be melded once the cause is gone
  (D13). When a name in an annotation can't be found, the report says which one (*proposed*, not built yet).
- **Always holds:**
  - What a constructor asks for is read once, at the bind, and stays (*recovered*).
  - The check of the whole system and the check of one spell can each run without the other (D36).
  - Replacing the plan of a spell holds that spell, and no other (D17, D18).
  - A plan that an older Melder cached is never used (D47).
  - A plan from an earlier run is used only while the code and the binding of every spell in the Book, the kind
    of world, and what each constructor parameter means are unchanged: what it asks for, what a `SpellMap` or a
    `SpellContract` names, and the plain values that its `override` hands over. Otherwise all plans of the Book
    are made anew. In doubt, plans are made anew (the owner, 2026-12-25). Built in 0.2.8361 (#464).
    The owner signed this off with the plan of #464 (2026-12-29), and with it what a later start doesn't notice:
    a `SpellMap` that names another ready object under the old binding name, and two consumers that give one shared
    object equal lists, and later different ones.
- **Used by, and uses:** Used by Spellbook, at conjure and at a late bind, by Meld for a check that is owed, and by
  DevOps Control Plane. Uses Binding Pipeline, for what was read at the bind, and DevOps Control Plane, where it
  records its result.
- **Threads** (D62, D63): a run's steps may be handed to the Book's worker threads. What a run finds out about a
  spell is kept with the spell, under its lock.
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): to release every reference that it
  holds, and to end what it owns. **Used:** the spell calls it for its plan and findings when the spell is cleaned
  up or gets a new plan (D12), and a run for what it builds for the whole Book when the run ends. A second cleanup
  does nothing. It holds what each step found out about a spell, and its plans. They end when the spell is cleaned
  up, or gets a new plan (*proposed*). The cache of plans on disk is no object, and stays.

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | The compiler of one run, its checks, and what it builds for the whole Book | The run | One for each run | When the run ends. A meld's door keeps one, and ends it with itself |
  | What was found out about a spell, and its plans | The spell (D12) | One for all, with its own lock | When the spell is cleaned up, or gets a new plan |
  | The two caches of compiled plans | Nobody | One for the process, each behind a lock | *Not kept today* (by reading): nothing ends them. Each keeps up to 4,096 entries for as long as the process runs |
  | The plans on disk | Files, and no objects | - | They stay |
- **How we'll know:** "Its checks", below, once it's written. Until then, the cases stand in
  `constructor_parameters.md`.
- **State:** Built. Known differences:
  - #390: an inherited constructor's names are looked up in the subclass. A class then can't be bound, or gets
    another object than it asked for.
  - #408: a class annotation is matched by the class's name alone. Another class of that name can arrive, and
    nothing raises.
  - #392: the check of a whole Book replaces every plan, also beside melds, and can freeze a spell.
  - It writes the finished plan into the creation context, which belongs to Meld.
  - By reading, two caches of compiled plans have no owner (the table under "Cleanup").
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Exception to structured concurrency: when a phase times out, the error goes out while a unit can still be running
  (by reading, not run).
- **Details:** `constructor_parameters.md`
- **Why:** `decisions/INDEX.md`, D5, D8, D9, D13, D17, D18, D36, D47 and D53. The facts stand on #398, in melder_0's
  answer A.
- **Still open:** 3 questions, at the end of `src_architecture_design.md`, under "Open questions: SpellCompiler".

## Its checks

The seven cases for #390 and the ten for #408 (D53) stand in `constructor_parameters.md`.

For **"everything releases its references"** (D64), *proposed*:

1. End each thing in the table under "Cleanup" the way its row says, and keep only a weak reference to one thing
   that it held. The weak reference is dead: nothing in Melder holds it. Not run.
