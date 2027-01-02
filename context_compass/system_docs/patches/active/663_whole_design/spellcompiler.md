# SpellCompiler: draft for the whole design (#663)

**Signed off:** Not yet. Lines marked with a decision or a ticket are signed already.

## For src_architecture_design.md

### Main parts

- **SpellCompiler** owns what Melder finds out about each spell, and the plan that builds it. It checks the graph,
  records the verdicts with DevOps Control Plane, and prepares builds. It builds no object itself, and it doesn't
  decide who may meld (*recovered*, read).
- **PhaseScheduler** owns the order of the steps of a conjure, a check and a load, and the worker threads that run
  them. It knows nothing about spells (*recovered*, read).

### Who may use what

- SpellCompiler is used by Spellbook (conjure, and a bind or notch after it), by Conduit (`validate_resolution()`),
  by Meld (a check that is owed) and, through Conduit, by a room's `devops_validate_pending` (*recovered*, read).
- It uses Binding Pipeline, Spellbook (own and borrowed spells), DevOps Control Plane, Meld, Creations (through the
  code it makes) and Nexus. It writes the finished plan into a part of Meld (*recovered*, read).
- Whoever replaces a spell's plan goes through that spell's creation gate: close, drain, replace, open (D18).
- PhaseScheduler is internal. Only Spellbook and Crystallizer use it (*recovered*, read).

### What holds everywhere

- **A broken graph is refused at conjure,** in both kinds of world (D5).
- **A change stands, and is checked after it.** When the check fails, it stays, broken, and the call raises (D13,
  D14).
- **A change marks, and the work is done again at the next meld or check** (D35). A warm meld doesn't get slower
  for it (D18).
- **Fixing one spell never stops the others** (D17).
- **What is unclear is refused, and what is missing waits** (D9).

### Open questions: SpellCompiler

1. A class has `__new__` and `__init__`, and they ask for different things. Melder fills in what `__new__` asks,
   Python hands the same to `__init__`, and the meld raises. Was that meant? *Proposed:* yes. Melder reads the one
   signature that Python shows for the class, and the guide says so.
2. A parameter has a shape that Melder doesn't read, such as `Sequence[Handler]` or two types in a union. Conjure
   says nothing, and the meld fails with Python's own `TypeError`. Should Melder say it? *Proposed:* the meld raises
   Melder's error, which names the class and the parameter. Conjure stays as it is.
3. After conjure, somebody binds a `unique` that takes a `unique_per_conduit`. The bind returns, and the first meld
   raises. Conjure refuses the same wiring. Does "the check follows in the same call" (D13) mean the graph rules too?
   *Proposed:* no. The bind checks the class on its own, as the transactions guide says, and the design says so.
4. Should the design promise that `validate_resolution()` answers as a world built fresh would? It looks only at
   what changes have marked, so a missed mark stays unseen. *Proposed:* promise it, and add no check of everything
   until a missed mark turns up.
5. The steps that work over the graph run one at a time in a Book. So an agent's first meld of `B` waits while `A`
   is compiled. Does that fit D17? *Proposed:* yes. The wait is one compile long, and no constructor runs in it.

## For src_components_design.md

### Component: SpellCompiler and Validation Pipeline

- **Signed off:** 2026-12-29, #464, 2026-12-30, #408, and 2026-12-31, #529 and #387, and the decisions and tickets
  that a line names. The rest is a draft.
- **Job:** Works out what a spell needs, checks the graph, and prepares how an object is built. It never builds one,
  and it doesn't decide who may meld (*recovered*, read).
- **Promises:** a plan from an earlier run is used only while the code and the binding of every spell in the Book, the
  kind of world, and what each constructor parameter means are unchanged: what it asks for, what a `SpellMap` or a
  `SpellContract` names, and the plain values that its `override` hands over. Otherwise all plans of the Book are made
  anew. In doubt, plans are made anew.
  A class annotation takes the class that it names, or another version of the same index (D53). A `list[...]`, a
  Protocol, `meld(TheClass)`, `purge` and `has_live_creation` go by the same rule. An index remembers the classes
  that it has served, also after a version is cleaned up, and a saved world keeps them. A class is known by its
  module and qualified name, and one made inside a function by the class itself. A type that is imported only for
  the type checker goes by its name. Built in Melder 0.2.8384.
  - What is unclear is refused (D8, D9). A missing input waits, and the meld names it (D9, D83, D93).
  - A name in an annotation that exists at the bind is taken as it is then (*recovered*, run).
  - A late bind checks each new class on its own, in the same call (D13); graph rules, such as lifetimes, are found
    at the first meld or check (*recovered*, run). A notch checks its version (D14).
  - `validate_resolution()` checks the classes that a change marked or an earlier check refused, one at a time, each
    held as a meld holds it. It takes turns with conjure, late binds and other changes of the Book (signed, #531).
  - A class that it refuses keeps its reasons, and every later meld names them (signed, #531).
  - A borrowed class is checked against its owner's Book (*recovered*, read, #580). A borrower that lacks a part is
    refused, and the owner isn't (D99).
  - A later start that finds nothing changed takes the saved plans, and doesn't judge the graph again
    (*recovered*, read). Plans of an older Melder are never used (D47). A damaged file is made anew (signed, #484).
- **Incidents:** a class that's refused because of a fault in a class it's built on has an incident that points to
  that one's (D25), also a class built on a broken one. A part that a borrower doesn't hold is the borrower's own fault
  and opens nothing for the part's owner (D99). In a dynamic world, a cleanup leaves each class that took what was
  removed with a `validation_required` incident that names it; that class's next meld or check closes it. Built in
  Melder 0.2.8407.
- **Contracts:** a `SpellContract` without a provider is a missing input like any other: the `override` of a
  meld can hand its value over, also on the class itself. The contract is answered by the Spellbook of the class
  that is melded. While nothing fills it, a meld that needs it raises before anything is built, and names the
  class, the parameter and the contract (D83). Built in Melder 0.2.8367.
- **What people see:** nothing is said when plans are made anew. Two mistakes that a first start refuses can go
  unnoticed on a later one: a `SpellMap` that names another ready object under the old binding name, and two consumers
  that give one shared object equal lists, and later different ones. Another class of the same name isn't injected:
  where the class itself isn't bound, the parameter waits or is refused as for any class (D8, D9), and the error says
  that another one of that name is bound.
  - A refused conjure raises one report that names each spell, the parameter and what to change (*recovered*, run).
    It can take two rounds: a graph rule isn't reported while a class is broken on its own (*recovered*, run).
  - A shape that Melder doesn't read gives Python's own error at the meld (*recovered*, run).
  - `validate_resolution()` raises for every fault it finds (signed, #531), once it has been through every class
    (*recovered*, read).
- **Always holds:** the check of the whole and the check of one spell can each run without the other (D36). Replacing
  a spell's plan holds that spell, and no other (D17, D18). A check calls no constructor (*recovered*, read).
- **Used by, and uses:** as in the architecture, "Who may use what". Nobody else replaces a plan.
- **Threads** (D62, D63): a conjure hands the pieces of a step to worker threads, and a check after it runs on the
  caller's thread (signed, #622). In one Book, the steps over the graph run one at a time (*recovered*, read).
  Nothing frees what was found out about a spell while a compile reads it (signed, #624). A lender that ends during
  a borrower's check doesn't fail that check (signed, #596).
- **Cleanup** (D57, D64): each owner releases what it holds, once. A second call does nothing.

  | What | Who owns it and ends it | Threads | When it's released |
  | --- | --- | --- | --- |
  | A spell's findings and plans | The spell (D12) | One for all, own lock | With the spell; findings after each run |
  | A run's results for the whole Book | The run (D12) | One for each run | When the run ends, also when it fails |
  | The compiler and its rules | The run, or a conduit for its melds | One each | With its owner |
  | Compiled code the process shares | The Aether (D64, #492) | One, behind locks | At the end of the Aether |
  | Saved plans on disk | Files, not objects | - | They stay, at most 100 in a folder (#509) |

- **How we'll know:** cases 1 to 14 in `tests_components_design.md`, and: report and no conduit; a waiting input
  named and filled by `override`; a failed late bind and notch stay and raise; a check of marked classes only, beside
  melds, with a repeated refusal; a borrower without a part refused alone; no reference left by each table row.
- **Known differences:** a lookup through a text spellframe, and `SpellContract(spellframe=...)`, still go by the
  name (#577).
  - On #577 the owner then kept contracts matching by name, so that half is a choice (signed, #577, 2026-12-30).
  - D18: a check waits for a meld inside a class for up to 30 seconds, and not one. No open ticket.
  - D57: a replaced plan is let go without its cleanup, because another thread may still read it. Nothing ends the
    part that serves override melds, or the helpers that choose how to build. No open ticket.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
- **Details:** `466_sort_the_design_docs/constructor_parameters.md`, what a constructor's parameter becomes.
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
  - Each step has a time limit: 60 seconds, or what `with_phase_scheduler_barrier_timeout` says, at most 5 minutes
    (*recovered*, read).
  - A conjure and a load use worker threads, and end them when they finish (signed, #622), also when they fail
    (*recovered*, read). There are 5, or what `with_phase_scheduler_workers` says (*recovered*, read).
  - A check after conjure runs on the caller's thread and starts none. The time limit is then looked at between
    pieces only, and a piece that never returns holds its caller (signed, #622).
- **What people see:** `PhaseExecutionError` when a piece raised, `PhaseTimeoutError` when a step took too long, and
  `PhaseSchedulerError` when a run was cancelled (*recovered*, read). A broken spell is none of these: conjure raises
  `SpellbookValidationError` (D5).
- **Always holds:** every piece that a worker takes reports once, done or failed (*recovered*, read).
- **Used by, and uses:** used by Spellbook and Crystallizer. Uses only the settings it is given (*recovered*, read).
- **Threads** (D62, D63): one scheduler for each Book, and one for loads. Its owner runs one run at a time. Pieces of
  one step run side by side on its workers (*recovered*, read).
- **Cleanup** (D57, D64): each owner releases what it holds, once. A second call does nothing.

  | What | Who owns it and ends it | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | The scheduler | The Book; the Crystallizer for loads | One for all | With its owner: the run, then the workers |
  | Its workers and their queue | The scheduler | Its own | After a conjure or a load (#622), or with it |

  Each worker is told to stop and waited for, up to 5 seconds. One that is still busy goes on, and stops when its
  piece returns (*recovered*, read).
- **How we'll know:** steps in order; a failing piece raises after its siblings have reported; a slow step raises at
  the limit; no worker thread lives after a conjure, a load or a check; a second cleanup does nothing.
- **Known differences:** D57: the stop signal of a run and its pieces are let go without their cleanup. No open
  ticket.
- **Made with:** the methods of the whole system (D59, D61, D63), with one step ending before the next starts.
  Exception to `concurrency/structured_concurrency`: after the time limit, the error goes out while a piece can still
  be running, because a thread can't be stopped (*recovered*, read).
- **Details:** none.
- **Why:** D61, D62, and #622: idle Books held threads, and on Windows each one cost about 32 MB.

## Evidence

Paths are under `src/melder/`. "Probe" is a small script run on 0.2.8431 (fe92047fd), one world per case.

**SpellCompiler**

- Job, owns, "builds no object": `aether/spellbook/spell_compiler/spell_compiler_system.py:25-90`,
  `spell_compiler_artifact.py:50-156`; no check path runs a constructor (`aether/conduit/meld/meld.py:1351-1394`).
- Used by and uses: `aether/spellbook/spellbook_creation_system.py:211-307, 1646-1715`;
  `aether/conduit/conduit.py:7724-7808`; `meld.py:1106-1146, 3076-3105`; imports of the compiler package.
- Annotation names fixed at bind: probe. A module name rebound between bind and conjure, plain and as text, still
  gave the first class. The signature is borrowed from the bind
  (`spell_requirements_finder/spell_requirements_finder.py:324-349`). A name unknown at the bind: not tried.
- Late bind: `spellbook_creation_system.py:1646-1687` (four steps only). Probe: the bind of a `unique` over a
  `unique_per_conduit` returned, the meld raised `scope_ordering_violation` with an incident, and again on the next
  meld; conjure raised the same at once. `docs/expert/transactions.md:16-23` says "the structural check".
- Two rounds: probe, ambiguity plus lifetime fault in one Book gave only `AMBIGUOUS_PROVIDER`;
  `spellbook_creation_system.py:1602-1615` raises after the first four steps.
- Unread shapes: probe, `Sequence[Handler]` and a union: conjure passed, meld raised `TypeError`.
- `__new__` with `__init__`: probe, meld raised `__init__() got an unexpected keyword argument`.
- Definition-only input (D93): probe, `UnresolvedInputError` at the meld.
- Saved plans skip the graph verdict: `spellbook_creation_system.py:256-270, 679-705`.
- Report and check behaviour: `conduit.py:7957-8087, 8206-8244`; `release_docs/0.2.8430.md`, the
  `validate_resolution()` section; #531, the plan signed on 2026-12-30 (comments of that day).
- Graph steps one at a time: `spellbook_creation_system.py:2218-2232, 2538-2544`.
- D18 difference: probe, a check of a marked class whose constructor was held 3 s returned after 3.0 s and did not
  raise at 1 s. The 30 s bound is read: `meld.py:927-950`,
  `aether/conduit/meld/creation_context/creation_context_rebuild.py:116`,
  `utilities/synchronization/creation_gate.py:740-743`.
- Replaced plan: `aether/spellbook/spell_compiler/phases/compiler_phase_5.py:177-218` (docstring), and
  `spell_compiler_artifact.py:334-354`.
- Override part and helpers: `codegen_creation_system/shared_assets/site_plan_override_runtime.py:165` has a cleanup
  with no caller (search); `codegen_creation_system/codegen_creation_system.py` and
  `codegen_planner/spell_codegen_planner.py` delete their discovery system without cleaning it.
- Process caches: `aether/aether.py:391-392`.

**PhaseScheduler**

- Order, fail-fast, time limit, no kill: `utilities/synchronization/phase_scheduler.py:38-218, 818-1042, 1070-1139`.
- Worker release: `phase_scheduler.py:727-764`; `aether/spellbook/spellbook.py:10772-10774, 11008-11010`
  (in `finally`).
- Settings: `aether/spellbook/configuration/spellbook_configuration.py:667-668, 1152-1205`.
- Restore scheduler owned by the Crystallizer's loader:
  `crystallizer/crystal_loader_system/crystal_loader_system.py:193-196, 253-265`.
- Let go without cleanup: `phase_scheduler.py:1110` replaces the signal, `413-479` never cleans it; no caller cleans
  a piece except the restore engine for its own (`crystallizer/crystal_loader_system/restore_engine.py:854`).
