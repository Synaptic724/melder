# SpellCompiler: draft for the whole design (#663)

**Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
already; lines marked *recovered* are not.

## For src_architecture_design.md

### Main parts

- **SpellCompiler** works out what Melder knows about each spell and the plan that builds it; the spell owns both
  (D12). It checks the graph, records the verdicts with DevOps Control Plane, and prepares builds. It builds no object
  itself, and it doesn't decide who may meld (*recovered*, read).
- **PhaseScheduler** runs the steps of a conjure, a check and a load in the order in which its owner registers them,
  and owns the worker threads of a conjure and a load. It knows nothing about spells (*recovered*, read).

### Who may use what

- SpellCompiler is used by Binding Pipeline, which has each constructor read at the bind (signed, #441), by Spellbook
  (conjure, and a bind or notch after it), by Conduit (`validate_resolution()`), by Meld (a check that is owed, and a
  class's first meld), by ConduitWard (a transfer drops the moved spell's plan, and a lend has the borrower check what
  it got), through Conduit by a room's `devops_validate_pending`, by Crystallizer (a load orders its steps with the
  compiler's work graph), by DevOps Control Plane (which asks it for the types that a committed change announces) and
  by the Aether (which clears the compiled code at its end) (*recovered*, read).
- It uses Binding Pipeline, Spell Examination Profiles, DI Descriptors and Contract Sockets, Spellbook (own and
  borrowed spells), the world's settings, the Book's cache, DevOps Control Plane, Meld, Creations and Managed Spell
  Pools (through the code it makes), and Nexus. It writes the finished plan into a part of Meld (*recovered*, read).
- Whoever replaces a spell's plan goes through that spell's creation gate: close, drain, replace, open (D18).
- PhaseScheduler is internal. Only Spellbook and Crystallizer use it (*recovered*, read).

### What holds everywhere

- **A broken graph is refused at conjure,** in both kinds of world (D5).
- **A failed late bind or notch stands:** the version stays, broken, and the call raises (D13, D14).
- **A change marks the spell, and the next meld or check reads the mark** (D35, #531). The meld path and its lock stay
  as they are (D18).
- **Fixing one spell never stops the others** (D17).
- **What is unclear is refused, and what is missing waits** (D9).

### Open questions: SpellCompiler

The document's question 3 goes: the release note of 0.2.8430 tells about #390.

1. The lifetime rule looks one step. `Report` (`unique`) takes `Builder` (`many`), which takes `Session`
   (`unique_per_spell_space`): conjure accepts it, and `Report` keeps the `Session` after its space closed it. A
   `SpellContract` does the same (B24). The Binding Pipeline's signed line says that a `unique` which takes something
   with a shorter life is refused. *Proposed:* the rule looks through a `many`, and at what a contract gets.
2. Should a fault of the plan step (it makes the build plan) be a fault like any check's? `SpellMap(Db, override="x")`
   bound late: the bind returns, the first meld raises `PhaseExecutionError`, and later melds an internal
   `RuntimeError`, with no incident. *Proposed:* yes: the report at conjure, and after it a broken class with its
   reason and incident (D13, D14, D25).
3. After conjure, somebody binds a `unique` that takes a `unique_per_conduit`. The bind returns, and the first meld
   raises. Conjure refuses the same wiring. Does "the check follows in the same call" (D13) mean the graph rules too?
   *Proposed:* no. The bind checks the class on its own, and the design says so; the transactions guide says only that
   the structural check runs.
4. Should the design promise that `validate_resolution()` answers as a world built fresh would? A bind that lands
   while a meld checks a consumer can be missed, and `validate_resolution()` passes while that class stays refused.
   *Proposed:* yes, once that and the plan-step fault are repaired. The check keeps looking at marked classes only.
5. May an automatic world refuse what D9 and D83 say waits? It refuses an empty required `list[...]` and every
   `SpellContract` at conjure, although a meld's `override` could supply the value (D83). In every world, an
   `Optional[list[...]]` with nothing fails its meld with `TypeError` (B37). *Proposed:* keep both refusals and say so
   in the design; the optional list is empty.
6. Should `SpellMap(X)` follow a notch, as `x: X` does? After `Service` is notched to a new class, `x: Service` gets
   it, and `SpellMap(Service)` says nothing is bound (B7). On 2026-10-25 (#211) the owner ruled that a meld answers
   what was registered, and that a caller who wants a notch followed injects by the Protocol or the address; D53 came
   later. *Proposed:* yes, because a notch goes on working (D53).
7. The shipped skill page on injection promises that a `list[...]` gets its providers in bind order. A notch puts the
   new version last, and a later start that takes the saved plans keeps the first start's order (B40). Should the code
   keep that promise? *Proposed:* yes: the order of the binds, with a new version in the place of the one it replaces.
8. A parameter that Melder won't fill ends in Python's `TypeError` at the meld, bare or inside `MeldExecutionError`:
   `Sequence[Handler]`, one named `cls` (S24), or a `__new__` that asks something else than `__init__`. Should Melder
   say it? *Proposed:* fill `cls` and `self` like any other; for the rest the meld raises Melder's error, naming class
   and parameter. `__new__` still counts.

## For src_components_design.md

### Component: SpellCompiler and Validation Pipeline

- **Signed off:** 2026-12-29, #464, 2026-12-30, #408, and 2026-12-31, #529 and #387: the paragraph that starts "a plan
  from an earlier run", Incidents, Contracts, the first paragraph of "What people see", the first sentence of "Known
  differences" and "Why". Lines that name a decision, or are marked *signed*, are signed too. The rest is a draft.
- **Job:** Decides which spells fill each parameter, whether a class or the graph is broken, whether a saved check and
  plan still fit, and how an object is built. It builds none and doesn't decide who may meld (*recovered*, read).
- **Promises:** a plan from an earlier run is used only while the code and the binding of every spell in the Book, the
  kind of world, and what each constructor parameter means are unchanged: what it asks for, what a `SpellMap` or a
  `SpellContract` names, and the plain values that its `override` hands over. Otherwise all plans of the Book are made
  anew. In doubt, plans are made anew. A class annotation takes the class that it names, or another version of the same
  index (D53). A `list[...]`, a Protocol, `meld(TheClass)`, `purge` and `has_live_creation` go by the same rule. An
  index remembers the classes that it has served, also after a version is cleaned up, and a saved world keeps them. A
  class is known by its module and qualified name, and one made inside a function by the class itself. A type that is
  imported only for the type checker goes by its name. Built in Melder 0.2.8384.
  - What is unclear is refused (D8, D9). A missing input waits, and the meld names it (D9, D83, D93).
  - A text annotation means what it means where the constructor is written (signed, #390). A plain default stays, and
    `self`, `cls`, `*args` and `**kwargs` are never filled. A class never directly takes a shorter-lived one by an
    annotation or a `SpellMap`: conjure, a meld's check and `validate_resolution()` refuse it. Through a `many` it can
    (B24) (*recovered*, run).
  - A late bind checks the new class in the same call (D13); lifetimes, and what it changes for other classes, show
    later (*recovered*, run). A notch checks its version (D14); `validate=False` leaves that to the first meld (D14).
  - `validate_resolution()` checks the classes that a change marked or an earlier check refused, one at a time, each
    held as a meld holds it. It takes turns with conjure, late binds and other changes of the Book (signed, #531).
  - A class that it refuses keeps its reasons, and every later meld names them (signed, #531).
  - A meld's check of a borrowed class reads its owner's Book (signed, #580); `validate_resolution()` resolves it in
    the borrower's. A borrower that lacks a part is refused (D99), and its owner isn't (*recovered*, read).
  - A later start that finds nothing changed takes the saved plans and doesn't refuse on the graph rules again
    (*recovered*, read). Saved plans only refer to the values of an `override` (signed, #464). Plans of an older Melder
    are never used (D47). A damaged file is made anew (signed, #484).
- **Incidents:** a class that's refused because of a fault in a class it's built on has an incident that points to
  that one's (D25), also a class built on a broken one. A part that a borrower doesn't hold is the borrower's own fault
  and opens nothing for the part's owner (D99). In a dynamic world, a cleanup leaves each class that took what was
  removed with a `validation_required` incident that names it; that class's next meld or check closes it. Built in
  Melder 0.2.8407. What is built further up isn't listed (signed, #387).
  An automatic world has no incidents (D25).
- **Contracts:** a `SpellContract` without a provider is a missing input like any other: the `override` of a
  meld can hand its value over, also on the class itself. The contract is answered by the Spellbook of the class
  that is melded. While nothing fills it, a meld that needs it raises before anything is built, and names the
  class, the parameter and the contract (D83). Built in Melder 0.2.8367.
- **What people see:** nothing is said when plans are made anew. Two mistakes that a first start refuses can go
  unnoticed on a later one: a `SpellMap` that names another ready object under the old binding name, and two consumers
  that give one shared object equal lists, and later different ones. Another class of the same name isn't injected:
  where the class itself isn't bound, the parameter waits or is refused as for any class (D8, D9), and the error says
  that another one of that name is bound.
  - A refused conjure raises a report naming each class that the current round refused, and what to change; a fault
    that only the plan step finds raises `PhaseExecutionError` (*recovered*, run).
    `validate_resolution()` raises for every fault it finds (signed, #531), after every class, unless a fault found
    in wiring or planning ends it there (*recovered*, read).
- **Always holds:** the check of the whole and the check of one spell can each run without the other (D36). Replacing
  a spell's plan holds that spell, and no other (D17, D18). A check calls no constructor (*recovered*, read).
- **Used by, and uses:** as in the architecture, "Who may use what". A spell's public `invalidate_spell()` also drops
  its plan, without the creation gate (*recovered*, run).
- **Threads** (D62, D63): what is found out about a spell is one object for all threads, written under its locks, but a
  check's verdict can overwrite a newer mark (B1), and a ready plan swaps its forms without the creation gate. A
  conjure hands the pieces of a step to worker threads, and a check after it runs on the caller's thread (signed, #622).
  One Book runs its steps over the graph one at a time (*recovered*, read). A compile pass frees a spell's data only
  when no other run can be reading it (signed, #624). A lender that shuts down during a borrower's check doesn't make
  that check fail with an internal `AttributeError` (signed, #596).
- **Cleanup** (D57, D64): each owner releases what it holds, once. A second call does nothing.

  | What | Who owns it and ends it | Threads | When it's released |
  | --- | --- | --- | --- |
  | What the bind read, a spell's findings and plans | The spell (D12) | One for all, own lock | With the spell; findings after a run, a late bind's at its first meld or check |
  | A compiler, and a run's results for the Book | The run (D12), or the scope that melds | One each | With its owner, also when a run fails |
  | Compiled code the process shares | The Aether (D64, #492) | One; read without a lock | At the end of the Aether |
  | Saved plans on disk | Files, not objects | - | They stay, at most 100 in a folder (#509) |
- **How we'll know:** cases 1 to 14 in `tests_components_design.md`, and: a report for each refusal; a waiting input
  filled by `override`; a failed late bind and notch stay and raise; only marked classes checked, beside melds.
- **Known differences:** a lookup through a text spellframe, and `SpellContract(spellframe=...)`, still go by the
  name (#577).
  - On #577 the owner then kept contracts matching by name, so that half is a choice (signed, #577, 2026-12-30). The
    rest are rows of `bug_report.md`, each shown under Details: D53 (B23) and #408 (M20) on names; D13, D14, D25
    and #531 on checks (B6, B20, B22, B25, B41, S7), and a class below a cycle with no pointer (D25; B46); D35 and D62
    on marks and melds beside changes (B1, B2, B35); D17 and D18 (B9, B12, B26, S14); turns beside a check (#531;
    B4); D9 and D83 (B37, M5, M2); lifetimes, against the Binding Pipeline's line of 2026-12-25 (B24, M1);
    cleanup, D12, D57 and D64 (B3, B39); borders (D59).
- **Made with:** the methods of the whole system (D59, D61, D63).
- **Details:** below, and the ten signed class cases in `466_sort_the_design_docs/constructor_parameters.md`.
- **Why:** the owner, 2026-12-25 (in doubt, plans are made anew), and #464. Built in Melder 0.2.8361. For the
  class rule: two classes of one name have nothing to do with each other, and the class object alone wouldn't do,
  because a new version is another one (D10, D14). #408. For the check: #531 and D17.

### Component: PhaseScheduler and UnitOfWork Orchestration

- **Signed off:** 2026-12-31, #622, the lines that name it. The rest is a draft.
- **Job:** Runs the steps of a conjure, a check or a load in their order. It knows nothing about spells, and it kills
  no thread (*recovered*, read).
- **Promises:**
  - A step starts only when every piece of the step before it has finished (*recovered*, read).
  - The first piece that fails stops the run. The error reaches the caller after the running pieces have finished, or
    the step's time limit has passed again (*recovered*, read). A later run isn't stopped by it (*recovered*, read).
  - Each step has a time limit of 60 seconds unless set: for a Book by `with_phase_scheduler_barrier_timeout`, at most
    5 minutes through that method, while `set_property` takes any value; for a load by the Crystallizer's
    configuration (*recovered*, read, run).
  - A conjure and a load use worker threads, and end them when they finish (signed, #622), also when they fail
    (*recovered*, read). A Book has 5, or what `with_phase_scheduler_workers` says; a load has 4, or what the
    Crystallizer's configuration says, and none with parallel restore off (*recovered*, read).
  - A check after conjure runs on the caller's thread and starts none. The time limit is then looked at between
    pieces only, and a piece that never returns holds its caller (signed, #622).
  - A late bind's own check runs outside the scheduler, and has no time limit (*recovered*, run; B45).
- **What people see:** `PhaseExecutionError` when a piece raised, `PhaseTimeoutError` when a step took too long, and
  `PhaseSchedulerError` when a run was cancelled (*recovered*, read). A broken spell is none of these: conjure raises
  `SpellbookValidationError` (D5).
- **Always holds:** every piece that a worker takes reports once, done or failed (*recovered*, read).
- **Used by, and uses:** used by Spellbook and Crystallizer. Uses only the settings it is given (*recovered*, read).
- **Threads** (D62, D63): one scheduler for each Book, and one for loads. Its owner runs one run at a time. Pieces of
  one step run side by side on its workers, in no promised order (*recovered*, read).
- **Cleanup** (D57, D64): each owner releases what it holds, once. A second call does nothing.

  | What | Who owns it and ends it | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | The scheduler | The Book; the Crystallizer for loads | One for all | With its owner: the run, then the workers |
  | Its workers and their queue | The scheduler | Its own | After a conjure or a load (#622), or with it |

  After a conjure or a load, each worker is told to stop and waited for, up to 5 seconds. One that is still busy goes
  on, and stops when its piece returns (*recovered*, run).
- **How we'll know:** steps in order; a failing piece raises after its siblings have reported; a slow step raises at
  the limit; no idle worker thread lives after a conjure, a load or a check; a second cleanup does nothing.
- **Known differences:**
  - D5: a fault found only when a class is wired or planned comes as `PhaseExecutionError`, not as the report (see
    SpellCompiler; B22, B36).
  - D57: the signal that cancels a run (B19), and the pieces of a step, are let go without their cleanup.
  - D57: a scheduler cleaned up while a run goes on leaves a busy worker waiting for good. No owner does that today
    (B43).
- **Made with:** the methods of the whole system (D59, D61, D63), with one step ending before the next starts.
  Exception to `concurrency/structured_concurrency`: after the time limit, the error goes out while a piece can still
  be running, because a thread can't be stopped (*recovered*, read).
- **Details:** none.
- **Why:** D61, D62, and #622: idle Books held threads, and on Windows each one cost about 32 MB.

## Details: SpellCompiler and Validation Pipeline

Finer behaviour. Every line is *recovered* unless it names a decision or a ticket. The other sections of
`466_sort_the_design_docs/constructor_parameters.md` are unsigned and partly out of date; this section is the newer.

### What a constructor's parameter becomes

- The constructor that counts is the one Python would call: a `__call__` on a metaclass, else the first `__new__` or
  `__init__` along the class's bases, `__new__` first in one class (read). A class with its own `__signature__` is read
  by that (run).
- A name that exists at the bind is taken as it is then; one that doesn't yet is looked up by name at the check (run).
- A class of the standard library or of a package is looked for like any class. Built-in types, `Any`, `object`, and
  a class whose module reads as `builtins`, are not (read).
- Nothing else is filled: a union of two classes, a `set`, `Sequence`, `dict` or `tuple` of providers, a generic class
  with parameters, `Annotated[...]` or a `type` alias (run; `dict`, `tuple` and generics read).
- Only a `SpellMap` or a `SpellContract` default asks Melder. `Optional[X]` without a default is filled as `X`: with
  nothing bound, the meld raises `UnresolvedInputError`, and doesn't pass `None` (run).
- An object that exists already, and a class whose signature Python can't read, ask for nothing (read).
- Where a real provider and a definition-only class both answer, the real one is used; a list holds real ones (read).
- A required `list[...]` with nothing in it is refused at conjure in an automatic world, and is empty in a dynamic one.
  A list holds its providers in the order in which they entered the Book; a notch puts the new version last, and a
  later start that takes the saved plans keeps the order of the start that made them (run).
- In one build, every place that takes a `many` or a managed spell gets its own object, and any other spell gives one
  object to all of them (read). Not promised: the order between objects that don't depend on each other (read).
- `SpellMap(X)` names the class object `X`, with or without a spellframe. After a notch to another version it finds
  nothing, while `x: X` and `meld(X)` get the new one; a `SpellMap` by spellframe and binding name follows (run).
- A value that the `override` of a `SpellMap` or `SpellContract` hands over reaches the constructor as the same
  object, when the provider is built for that consumer (read).

### What breaks a class, and what only warns

- Refused at conjure (D5): several providers for one parameter (D9); a class asked for that is bound only under a
  spellframe or binding name, with that place named (D8); a class that needs itself, is in a cycle or reaches one, a
  list of what it is bound under counting (run); `*args` or `**kwargs` annotated with a class; contracts whose
  addresses lead back to their consumer (read). In an automatic world also every `SpellContract`, and a required list
  with nothing in it (run). A contract gets its providers only from a borrow, so two providers for one, or a
  definition-only one, are refused by a later check (read).
- Lifetimes, longest first: `unique` and managed together, cluster, lineage, conduit, spell space. A `many` may take
  any, and any class may take a `many` (read).
- Warnings, never refusals: a typed parameter or `SpellMap` with nothing to fill it, also when only a definition-only
  class answers; in a dynamic world a `SpellContract` with no provider; past 2,000 classes or 10,000 dependencies in
  one class's graph, a depth over 50, or more than 100 takers of one class; a class that takes a function or a lambda;
  an empty list in a dynamic world (read). But a `SpellMap` with an `override` that picks a definition-only class
  refuses conjure (run).

### What people see

- A report names each fault of a class with its code, and a program reads those codes from the findings of the error's
  `broken_spells`. The codes of the whole-graph rules stand only in the text (run). Codes and wording aren't promised
  (D60). A cycle or a lifetime fault names the classes, not one parameter (run).
- A conjure can take three rounds: each class's own faults, the rules over the whole graph, then the plans (run).
- A check passes over a class that another thread is still late-binding, and what would be built on it: that bind
  checks it (read).
- A contract cycle, a version drift and two versions in one graph print ids only, and no remedy (read).
- A shape that Melder doesn't read, with no default, gives Python's `TypeError` at the meld, inside
  `MeldExecutionError` unless Melder builds the class alone and it isn't managed (run).
- Warnings are logged only when `conjure(validation_warnings=True)` asks, only each class's own, to the Book's
  logger. They name a required parameter that Melder won't fill, but not one called `self` or `cls` (run). With no
  logger on the Book and none registered with Melder, nothing shows (run). The graph rules' warnings stay on the
  conduit's state (read).

### Limits and plans

- A chain of annotations of any length is checked without recursion (#574). At Python's default recursion limit, a
  chain of shared objects longer than about 1,000 conjures, and its first meld raises `RecursionError` (signed, #574).
- Conjure time grows with the square of a chain's length (signed, #587); a few thousand links can reach a step's time
  limit. A chain of a few thousand `SpellContract`s fails conjure with a `RecursionError` (read).
- A class's plan is made ready at its first meld, and a plan for a new set of `override` keys at that set's first use
  (read). Two threads can build one class's plan at once, and when one fails, later melds of it can wait for good (B26;
  run). A class keeps at most 256 such plans, and each length of a positional list adds one of its own. The process
  keeps at most 4,096 compiled shapes in each of two caches, the oldest dropped first (read).
- A plan's own forms change in place, without the gate: made ready at its first meld, and with the setting
  `generalized_singleton_specialization_enabled` (off unless set) swapped to a faster form and back. Only a meld does
  it (read). After a purge it isn't swapped back (M1).
- A saved plan that can't be loaded is made again at that class's first meld, and nothing is said (read).
- The cache folder is trusted like code: what lies there is loaded (F12).
- A Book that holds an existing object whose class defines `__eq__`, such as a dataclass instance, checks every class
  again at each start, and so does a start that asks for the warning report (read).

### Known differences, as they show

- A name given before its class is defined (D53; B23): a class of that name from elsewhere is injected, also when the
  right one is bound under a binding name (run).
- A fault that only planning finds, such as two payloads for one shared provider or a payload that is a text (B22, B36):
  conjure raises `PhaseExecutionError` and no report. After conjure the bind or notch returns, the first meld raises
  that error, and every later one an internal `RuntimeError`, with the class recorded as checked (run). A check that
  meets this fault, or the next one, ends at once, and other faults aren't reported (read).
- A fault found when providers are picked, such as a `SpellMap` with a payload that picks a definition-only class (B6):
  the late bind raises a bare `RuntimeError`, the class has no broken mark and no incident (run); a notch is undone
  (read).
- A cycle closed by two late binds (B25): one member is marked broken and has its incident. The other isn't, and until
  `validate_resolution()` runs its melds raise a cycle error, its partner's or an internal one (run).
- A bind that lands while a meld checks a consumer (B1): the check writes "valid" over the new mark, and the class
  stays refused though its provider is bound; `validate_resolution()` passes it (run).
- A meld beside a lend or take-back of what it needs (B35): refused with no reason given, or an internal error; melds
  work again once the changes stop (run).
- A refusal for a missing contract can come after other shared parts were built (M5; run). With the specialization
  setting, a part built anew in a child can get the `SpellContract` or `SpellMap` object itself as its value, and the
  meld succeeds (M2; run).
- An automatic world refuses an empty required list and every `SpellContract` at conjure, and an `Optional[list[...]]`
  with nothing bound fails its meld with Python's `TypeError`, in both kinds of world (B37; run).
- A check waits for a meld inside a class for up to 30 seconds (B9; read). The first `validate_resolution()` after
  conjure checks every class that another is built on, also with nothing changed, in both kinds of world (B41; run).
- Lifetimes (B24): a `unique` that takes a per-conduit object through a `SpellContract` keeps it after its scope closed
  it (run), and a `many` between them does the same (conjure accepts it; run).
- Never ended, only let go of: what reads a constructor, what picks the kind of plan, what a graph check builds to
  work with, a replaced or earlier graph, and what serves a class's melds once its plan is ready (D57; B19; read). The
  graph check's verdict is one object on every spell of a run, ended by the first that releases it (D12, read). After
  a step's time limit a run's compiler is ended while a piece may still use it (read).
- An ended root leaves its Book in memory until the world ends, through a hook the DevOps Control Plane holds (B3;
  run). A borrower's plan keeps what a loan lent, after the loan and the lender are gone, until its next meld or check
  (B39; run).
- Borders (D59): the compiler writes into a spell what it depends on, which ends its ready plan, and whether it needs
  a spell space; it writes the finished plan into Meld's context, the one of these that the HLD's list of leaks has.
  It reads the Spellbook's maps and the world's settings directly, and publishes to Nexus through a private call of the
  Book. The code it makes takes idle objects from a pool's own queue and reads inside stores, pools and spells. The
  report's error class knows the compiler's codes (read).
- A notch that waits for a running build holds new melds of other spells (B12; run).
- A meld beside a late bind of what it takes can be refused as broken (B2; run).
- A bind in an aborted window, such as one inside `except`, isn't checked (S7, B20; run).
- With transactions off after conjure, a check and a notch take no turns with other changes (B4; run).
- Two classes that `type()` makes under one name count as one, and the wrong one is built and injected (M20; run).
- A class built on a class that needs itself, or on a cycle, has an incident of its own that points nowhere (D25;
  run).
- `cleanup_spell` goes ahead after 10 seconds, and `set_new_policy` at once, beside a running check (#531; run).
- `invalidate_spell()` beside melds makes them fail with internal errors (S14; run).

## Evidence

Paths are under `src/melder/`. One that doesn't start with `aether/`, `crystallizer/` or `utilities/` is under
`aether/spellbook/spell_compiler/`, or is a file named in full before. "Run" is a small script on 0.2.8436 to
0.2.8438 (between them only skill texts and generated files changed), one fresh world per case; where it says
"earlier", on 0.2.8431 to 0.2.8434.

**SpellCompiler, main parts and use**

- Job, owns, builds no object: `aether/spellbook/spell_compiler/spell_compiler_system.py:25-90`,
  `spell_compiler_artifact.py:50-156`; a check runs no constructor (`aether/conduit/meld/meld.py:1351-1394`).
- Used by: `spell_examiner/strategies/resolution_profile_strategy.py:30-66` (bind);
  `aether/spellbook/spellbook_creation_system.py:211-308, 1646-1715`; `aether/spellbook/spellbook.py:4700-4750`
  (notch); `aether/conduit/conduit.py:7724-7808, 8435`; `meld.py:1206-1253, 3076-3105`;
  `aether/conduit/conduit_ward/transfer/transfer_of_ownership.py:1608-1612, 2232-2237`;
  `aether/conduit/conduit_ward/conduit_ward.py:3915-3923` (a lend).
- Uses: `spell_requirements_finder/spell_requirements_finder.py:324-349`;
  `validation/strategies/contract_provider_presence_strategy.py:150-266`; `structural_snapshot/structural_snapshot.py`
  (`326-400`, `739-757`); `codegen_creation_system/shared_assets/site_plan_lowering.py:1965-1990` (pools);
  `phases/compiler_phase_4.py:148-168` (verdicts to DevOps).

**SpellCompiler, component lines**

- Text annotation and names at the bind: `spell_requirements_finder.py:426-527`; run (earlier): a module name rebound
  between bind and conjure still gave the first class.
- Defaults and never-filled names: `spell_requirements_finder.py:1197-1202, 1270-1311`; run: a parameter named `cls`
  got nothing and the meld raised `TypeError`.
- Direct lifetime: `system/validation/scope_ordering_strategy.py:68-131`; run: conjure refused `unique` over
  `unique_per_conduit`; earlier: the late-bound pair bound, and its melds were refused with an incident.
- Lists: `system/validation/empty_collection_strategy.py:143-278`, `phases/compiler_phase_3.py:770-788, 865-950`; run:
  empty list refused in automatic, `[]` in dynamic; a notch of the first of three gave b, c, a2; a second start that
  bound in the opposite order got the first start's order.
- One build: `spell_analyzer/strategies/spell_occurrence_graph_analyzer_strategy.py:762-773`.
- Late bind: `spellbook_creation_system.py:1646-1687` (four steps only); run: a late second provider returned, and the
  older consumer's next meld raised. `validate=False`: `spellbook.py:4720-4722`.
- Borrowed class: `meld.py:1376-1394`, `1396` on.
- Later start: `spellbook_creation_system.py:256-270`.
- Report, three rounds: `spellbook_creation_system.py:1602-1615, 2098-2122`; run: two payloads for one shared provider
  and a text payload each made conjure raise `PhaseExecutionError`.
- Unread shapes: run: `Sequence`, union, `Annotated`, `set`, `type` alias conjured and raised `TypeError`; beside an
  injected parameter, `MeldExecutionError` chained from it.
- `validate_resolution()` ends early: `conduit.py:7981-7989, 8067-8084`; run: a provider-picking fault raised from it.
- Replace a plan: as listed under "Used by".
- Threads: `spellbook_creation_system.py:2218-2238` (run lock); `meld.py:425-437, 3076-3105`.
- Cleanup table: `spell_compiler_artifact.py:158-233, 285-332, 395-426`; `phases/compiler_phase_5.py:177-253`;
  `system/resolution_run_artifacts.py:172-206`; `executor_code_cache.py:40-150`,
  `executor_factory_cache.py:55-60, 109-170`; `aether/aether.py:391-392`.

**Known differences**

- D53: run: `pool: "Pool"` bound before `Pool` was defined got another module's `Pool`, the right one being bound
  under a binding name.
- Plan step: run, and a notch earlier: a late bind returned, meld raised `PhaseExecutionError`, later melds
  `RuntimeError` ("Cannot build CreationContext ..."), `validate_resolution()` passed;
  `spellbook_creation_system.py:1827-1878`.
- Fault found when providers are picked: run: a late bind, its meld and a check each raised a bare `RuntimeError`;
  a notch undoes (`spellbook.py:4722-4745`).
- Late cycle: run, both meld orders: one member got the report and its incident; the other's melds named no
  incident, raising a cycle error from inside or its partner's report, and it held a `validation_required` incident.
- Lost mark: `phases/compiler_phase_4.py:134-168`,
  `aether/aetheric_frame/dev_ops/spell_system_states/spell_system_state.py:383-457`; run: the provider was bound
  while the consumer's check was held; later melds and a check still refused it.
- Lend beside meld: run, 10 s: one thread lent and took back, two melded; refusals with no reason,
  `PhaseExecutionError` and `RuntimeError` came; without the changing thread, melds raised nothing.
- D83: run: five shared siblings built before the refusal; with the setting, a child conduit's meld passed the
  `SpellContract` object to the constructor, and earlier a `SpellMap`.
- Automatic refusals and optional list: run. Lifetimes: `scope_ordering_strategy.py:106-108`; run: a borrowed
  `unique_per_conduit` taken by contract, and a `many` over a spell space's object, stayed closed inside a `unique`.
- First check: run: on a chain of three, the first check looked at the two lower classes, the second at none, in both
  kinds of world; `conduit.py:8222-8244`.
- D18: `aether/conduit/meld/creation_context/creation_context_rebuild.py:116`,
  `utilities/synchronization/creation_gate.py:740-743`; run (earlier): a check returned after 3 s, not at 1 s.
- D57, D64: `phases/compiler_phase_5.py:621-680` (hook); run: 20 of 20 ended roots' Books alive, held by the hook; a
  borrower's plan held the lender's object until its next meld. Never cleaned:
  `codegen_creation_system/shared_assets/site_plan_override_runtime.py:165-195` (no caller),
  `codegen_planner/spell_codegen_planner.py:50-62`, `codegen_creation_system/codegen_creation_system.py:40-58`.
- D59 and Details: `phases/compiler_phase_3.py:1838`, `aether/spellbook/spell.py:2063-2068`,
  `phases/compiler_phase_5.py:217`;
  `artifact_processor/strategies/spell_occurrence_contract_processor_strategy.py:464-489`;
  `utilities/custom_exceptions/spellbook_validation_error.py:100-143`.

**Details**

- Parameter shapes: `spell_requirements_finder.py:663-690, 1363-1468`. `SpellMap` after a notch:
  `phases/compiler_phase_3.py:1192-1216`; run, and earlier by spellframe and binding name. Handed values:
  `shared_assets/codegen_signature.py:169-216`.
- Breaks and warnings: `validation/strategies/` (`parameter_policy_strategy.py`, `self_validation_strategy.py`,
  `circular_dependency_strategy.py`, `binding_resolution_cycle_strategy.py:270-302`,
  `contract_provider_presence_strategy.py:150-266`), `system/validation/root_scale_limit_strategy.py:47-75`.
- Report: run; `spellbook_creation_system.py:450-520` (warnings). Ids only: under `system/validation/`,
  `contract_graph_cycle_strategy.py:142-157`, `contracted_version_drift_strategy.py:96-112`,
  `lineage_version_conflict_strategy.py:95-117`. Contract chain recursion: `contract_graph_cycle_strategy.py:180-219`.
- Saved plans: `structural_snapshot.py:371-400`, `phases/compiler_phase_3.py:581-603`,
  `spellbook_creation_system.py:795-848, 1093-1130`.
- Ready plans: `codegen_creation_system/strategies/solo/hydration/solo_hydrator.py:124-195`,
  `codegen_creation_system/strategies/generalized/hydration/generalized_hydrator.py:166-268, 339-352, 523-647`.
- Override plans: `site_plan_override_runtime.py:116, 225-300`. Graph verdict: `phases/compiler_phase_6.py:365-372`.

**PhaseScheduler**

- Order, fail-fast, limits, no kill: `utilities/synchronization/phase_scheduler.py:38-218, 818-1064, 1070-1139`.
- Limits and workers: `aether/spellbook/configuration/spellbook_configuration.py:665-670, 1152-1206`;
  `crystallizer/configuration/crystallizer_configuration.py:540-600`; `crystallizer/crystallizer.py:680-690`.
- Reports once: `phase_scheduler.py:766-813`. Release: `phase_scheduler.py:727-764`,
  `spellbook.py:10762-10774`, `crystallizer/crystal_loader_system/crystal_loader_system.py:296-314`.
- Run: after a timed-out run and `release_workers()`, the worker ended when its piece returned; after `cleanup()`
  during a run, it stayed alive.
- Signal and pieces: `phase_scheduler.py:1110-1111, 413-479`; only the restore engine cleans its pieces.

**Changes after the break check** (`coverage/check_spellcompiler.md` names the probes, in the session scratch folder
`design/break/`)
- Users: `crystallizer/crystal_loader_system/restore_engine.py:1058-1062`,
  `aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py:925-957`, `aether/aether.py:391-392`.
- Step order: `aether/spellbook/spellbook_creation_system.py:2079-2120`, `restore_engine.py:1200`.
- `__signature__`, shapes: run `p_shapes`. Contracts at conjure: `validation/strategies/`
  `contract_provider_presence_strategy.py:150-266`; run `p_refusals`.
- Two builds of one plan: runs in `spellcompiler/b26/`.
- Time limit: runs `p_sched` (`set_property`), `p_limit` (late bind).
- A waiting notch: run `p_b12`. `invalidate_spell()`: run `p6_stress`. Pointing incidents: runs `p_point`, `p_point2`.
- `type()` names: run `p_names`. Turns: runs `p_turns`, `p_b4`.
- The skill page: `src/melder/.agents/skills/melder/references/resolving/injection.md`, "Every implementation at once".
