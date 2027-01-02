# Foundations: draft for the whole design (#663)

**Signed off:** Not yet. Lines marked with a decision or a ticket are signed already.

## For src_architecture_design.md

### Main parts

A **world** below is one AethericFrame: a separate set of conduits, names and spells inside one process.

- **Public API and Runtime Guardrails** is `import melder`: the public names, the start of the Aether, and the
  warning about an unfit Python (*recovered*, read).
- **Packaged Hardcopy Documents And Public Helper Exports** ships Melder's own context documents in the package, so
  agents can read them without a world, and `ProtocolCrafter` (*recovered*, run).
- **Aether Singleton (Global Runtime)** is the one root of a process. It makes and finds worlds, owns the services
  and the process-wide settings, and ends all of it (*recovered*, read).
- **AethericFrame Services** is one world: its roots, their names, the clusters, the spell addresses, and the parts
  that watch over changes in it (*recovered*, read).
- **Logging and Initialization Helpers** is how every part logs to what the program gave, and how runtime objects
  get their ids (*recovered*, read).
- **String Enum Value and Persistence Compatibility**, with **Enum Names and Recorded Terminal Intent** (one entry):
  Melder's choices are enums whose values are plain text, and old records stay readable (*recovered*, read).
- **Storage Folders** says where everything that Melder stores lies. It uses nothing else of Melder, so code that
  runs at import can use it. Each part keeps its own saving, loading and cleanup.
- **Utilities** are the small building blocks that parts share: the cleanup base, locks, the elastic pool, weak
  containers, helpers and error types (*recovered*, read).
- **Build Assets** are tables generated from the source and shipped with it: Melder's own class list, the class
  descriptions for agents, and the packaged documents (*recovered*, read).

### Who may use what

Every part that saves or loads asks Storage Folders for its folder, for both. No part works out a folder itself.

- Programs, and packages built on Melder, import from the package root. Melder's own parts never do: each imports
  from where a thing lives (*recovered*, read).
- Every part may use Logging and the Utilities. The Utilities use no runtime part, but for the logger helper and two
  error types that describe spells (*recovered*, read).
- Only the Aether makes and ends the services and the registry of worlds (*recovered*, read). A service that
  somebody ends on its own is that caller's mistake (#504).
- The Aetheric Mediator, which the Aether owns, knows nothing about the Aether (D24).
- A world that somebody finds through the Aether is borrowed. It grants no lease (*recovered*, read).

### What holds everywhere

- Melder needs Python 3.14 or later (*recovered*, read), and no other package (D49). *Not built yet:* #407.
- Whatever a part holds ends when its scope ends, in a fixed order. What is only borrowed is let go of, and not
  ended (D57, D64).
- A cleanup can be called again and does nothing. A method that needs a live object raises afterward
  (*recovered*, read).
- What is cached for the whole process and holds something of the program is released when the Aether ends
  (D64, #492).
- Melder logs nothing until the program asks for it (*recovered*, read).

### Open questions: Foundations

1. **Whose is a logger that a program gives Melder?** A channel resolver returns one shared logger. A root ends, and
   Melder calls that logger's `cleanup()` three times, and once more when the world ends (run).
   *Proposed:* it's the program's. Melder lets go of it, and never calls its cleanup (D57).
2. **May Melder change the level of that logger?** A program attaches its logger, set to `ERROR`. Melder sets it to
   `INFO` (run), so lines of the program itself start to appear. *Proposed:* no. The level stays as it was given.
3. **Which utilities are public?** The utilities epic of 2026-07-19 recommended exporting `SafeGuard`,
   `CounterSwitch`, `FastSwitch`, `IDBuilder`, `InitHelpers`, `EnumHelpers` and the weak containers. None is on the
   root. *Proposed:* none of them is public. Of the utilities, only `Cleanable`, the ULIDs and the errors are.
4. **Which calls of a found world are public?** The guide ends a world with
   `md.Aether().find_frame("ops").cleanup()`, and a load's error names `.conduit_cloud.delete_cluster(...)`. The
   world object has many more calls. *Proposed:* `cleanup`, `conduit_cloud` for clusters and
   `shared_spellbook_configuration`. The rest is Melder's own.
5. **Is a Book that never conjured meant to outlive its world?** A Book binds `Service` in world `ops`, and `ops` is
   ended. `Service` can't be bound again until somebody cleans that old Book up (run). *Proposed:* keep it. The Book
   is the caller's, and the guide says to clean it up.

## For src_components_design.md

### Component: Public API and Runtime Guardrails

- **Signed off:** Not yet.
- **Job:** The one place that a program imports from. It gathers the public names, starts the Aether and warns about
  an unfit Python. It adds no behavior of its own (*recovered*, read).
- **Promises:**
  - Melder is one package with one release. The core and the three services come together (D58).
  - Importing Melder builds the Aether, and no world (#496).
  - What a user holds and calls, the public enums and the errors that a user can catch are on the root (the owner,
    2026-07-19, story `melder_init_composition_story`).
  - A name on the root is the same object as at its own place, not a copy or a wrapper (*recovered*, read).
  - Nothing public is promised to stay until the interface is stable, after 0.4. A break is in the release note (D60).
  - Installing needs Python and nothing else (D49). *Not built yet:* #407.
- **What people see:** On a Python that isn't free-threaded, a warning, and the import goes on (*recovered*, run).
  Below 3.14, the package can't be installed. Run from source there, the import fails with a `NameError` before any
  warning (*recovered*, run).
- **Always holds:** No part of Melder imports from the root (*recovered*, read).
- **Threads:** It runs once for the process, under Python's import lock. Nothing changes it later (*recovered*, read).
- **Cleanup:** It holds names and plain package facts, for the life of the process. There is nothing to end. What it
  started is the Aether's, and ends with `Aether().cleanup()` (*recovered*, read).
- **Used by, and uses:** Used by programs and by packages built on Melder. Uses the public names of every part, and
  starts the Aether (*recovered*, read).
- **How we'll know:** every listed name imports and is the same object; no world after import; the warning on a
  build that isn't free-threaded; install with no other package (#407).
- **Known differences:**
  - #407: `pip` is still required.
  - `StorageFolderError` is raised by two public saves and isn't on the root. It is an `OSError`, so it can be
    caught as one. No ticket.
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** none.
- **Why:** `decisions/INDEX.md`, D49, D58, D59 and D60.

### Component: Packaged Hardcopy Documents And Public Helper Exports

- **Signed off:** Not yet.
- **Job:** Carries Melder's architecture, components and source graph inside the package, for agents to read, and
  exports `ProtocolCrafter`. It doesn't change the runtime. The root's configuration classes belong to the Aether
  (*recovered*, read).
- **Promises:**
  - `__architecture__`, `__components__`, `__graph_network__` and `__graph_details__` can be read with no world
    (*recovered*, run).
  - Their text is loaded at the first read, not at import (*recovered*, run).
  - A reader takes bounded pieces: the list of sections, a search, one section, or chunks (*recovered*, read).
  - `verify()` says whether the shipped text is still the one that was built (*recovered*, run).
  - A document that failed its check at build raises with the reason when read. It never answers with empty text
    (*recovered*, read).
  - `ProtocolCrafter` writes only where the caller says. It adds or removes one protocol in a file, or writes a
    module (*recovered*, read).
- **What people see:** An unknown section raises `KeyError`, and names the document (*recovered*, run).
- **Always holds:** The text is that of the build, not of the working tree (*recovered*, read). Whatever stands in
  the three context documents ships in every release (*recovered*, read).
- **Threads:** One view for all threads. Two first readers may load twice, and neither sees half a table. Later reads
  take no lock (*recovered*, read). A crafter has its own lock; two crafters on one file aren't kept apart
  (*recovered*, read).
- **Cleanup:** The four views live as long as the process, and the end of the Aether doesn't drop loaded text. A
  reader of chunks is the caller's. A crafter is the caller's too, and holds only its lock (*recovered*, read).
- **Used by, and uses:** Used by agents and programs. Uses Build Assets. It uses no world (*recovered*, read).
- **How we'll know:** read with no world; no document text loaded after import; `verify()` is true in the built
  package; a failed document raises; the crafter touches only the named file.
- **Known differences:** none.
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** none.
- **Why:** not written down.

### Component: Aether Singleton (Global Runtime)

- **Signed off:** 2026-12-29, #492, the lines below, approved with the plan of wave 5 of #497. The rest of the
  entry isn't signed yet.
- **Job:** The one root of a process. It makes and finds worlds, owns the process-wide services and settings, and
  ends them. It builds no objects and checks no spells (*recovered*, read).
- **Promises:**
  - The two caches of compiled plans that the process shares are released at the end of the Aether, and so is
    the cache of names that holds classes of the program. A restart in the same process takes longer for it.
  - There is one Aether at a time, and `Aether()` gives it (*recovered*, read).
  - The services are set up in one order: Aether, Crystallizer, MutationResearch, Nexus, and then worlds (D39).
  - Spell ids are kept in one registry for the process, or one for each world, as configured. The first world born
    settles which, whoever makes it (D7).
  - While a world exists, `configure` and `activate` refuse another spell id setting or another home for Melder's
    files (*recovered*, read).
  - A world is made by the first Spellbook or room that names it. `find_frame`, `get_frame` and `list_frame_names`
    never make one (*recovered*, run).
  - A lookup of a conduit in the world "default" makes that world when it's missing, and so settles the settings.
    A missing world of another name raises (*recovered*, run).
  - Finding a world that exists never waits for a load. Making one on another thread waits 30 seconds at most, and
    is then refused (D37).
  - After `cleanup()`, a program can begin again. Each Spellbook stays with the Aether it was built with, and a
    world that is ended from above ends completely (#496). A Book that never conjured isn't ended (#496).
  - A conduit that a lookup gives is borrowed (*recovered*, read).
- **What people see:** A cleaned Aether that somebody still holds raises (*recovered*, read). When somebody has
  ended a service alone, the next new Spellbook raises and says to end the Aether and begin again (#504).
- **Always holds:** At most one world of a name (*recovered*, read). Two worlds born at the same moment claim their
  names under the Aether's one identity, and so share those claims; kept by the owner (2026-12-19, #209).
- **Threads:** One object for all threads. One lock for its making, its end and the list of worlds. Lookups take no
  lock (*recovered*, read).
- **Cleanup:** It owns the worlds, the services and the registries. `Aether().cleanup()` ends them once, in this
  order (*recovered*, read):
  1. The load gate and the Mediator, so that whoever waits is woken.
  2. Each world. One that fails is logged, and the next one is ended.
  3. Managed objects' registry, spell id registry, installed packages, Crystallizer, MutationResearch, the installed
     configuration, Nexus, the logger provider.
  4. The process-wide caches, and its own logger last.

  The storage folders are let go of. A configuration that was replaced is let go of, not ended (*recovered*, read).
- **Used by, and uses:** Used by programs (settings, logger, lookups, the services, its end), AethericFrame,
  Spellbook, SpellCompiler, ConduitWard, Meld, Crystallizer, MutationResearch and Nexus. Uses AethericFrame, the
  Aetheric Mediator, Conduit, Creations, Binding Pipeline, SpellCompiler, DevOps Control Plane, Transaction
  Admission Plane, the three services, Storage Folders, Logging and the Utilities. Taking the load gate for a load is
  the Crystallizer's alone (*recovered*, read).
- **How we'll know:** #492's check; order of setup and end; settings refused while a world exists; lookups that make
  no world; a second run in one process; the error after a service was ended.
- **Known differences:** none for these lines. ("These" are the signed cache lines.) For the rest:
  - D62, D57: while one thread ends a world, another thread's `Aether().cleanup()` returns before that world is
    done, and the first thread gets "Crystallizer has already been cleaned" (run, 0.2.8431). No ticket.
  - D57: when one service's cleanup raises, the services after it aren't ended, and the next Aether hands out the
    old ones (run, 0.2.8431). No ticket.
  - #520: a failed load leaves its saved settings on an Aether that had none (D73).
  - D59: the Aether writes a world's shared configuration, which is the world's own data (`hld.md`, "Where the
    borders leak", place 9). No ticket.
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** none.
- **Why:** `decisions/INDEX.md`, D64 and its note of 2026-12-29. Built in Melder 0.2.8367. For the other lines:
  D7, D24, D37 and D39.

### Component: AethericFrame Services

- **Signed off:** Not yet.
- **Job:** One world: it holds the root conduits and their names, the clusters, which spell holds which address, and
  the parts that know what is valid and what changed. It resolves nothing and links to no other world
  (*recovered*, read).
- **Promises:**
  - The first conjure settles whether the world is dynamic. A later wish for the other isn't an error (D3). The
    world's settings are then fixed; a later different set is ignored with a warning (*recovered*, read).
  - One address has one active spell in a world (D84).
  - A name belongs to one live root or named child conduit of a world (*recovered*, read).
  - Ending a world, with `Aether().find_frame(name).cleanup()`, ends everything it holds (#496). The name can be
    used again (*recovered*, run).
  - At its end, a borrower closes before its lender. In a ring, one closes after what it uses (#403).
  - A conduit whose end fails is logged, and the rest of the world is still ended (*recovered*, read).
  - A Book that hasn't conjured isn't ended with the world. Its spell ids stay taken until somebody cleans it up
    (*recovered*, run).
- **What people see:** `find_frame` gives `None` for an ended world, and `get_frame` raises (*recovered*, read). A
  warning about ignored settings is seen only with logging on (*recovered*, read).
- **Always holds:** One spell id registry for each world or for the process (D7). The world's settings are bound
  once (*recovered*, read).
- **Threads:** One object for all threads, with one lock for its own lists, which its end holds throughout. The
  parts inside guard themselves (*recovered*, read).
- **Cleanup:** The world owns what is below. It is ended by the Aether's end or by its own `cleanup()`, once, in
  this order (*recovered*, read):
  1. Its root conduits, borrowers first. Each ends its scopes, objects and Book.
  2. Its lists of spells, and its own spell id registry when it has one.
  3. The named conduits and the clusters.
  4. The check states, the control plane, the topology list, the address list, the count of running checks.
  5. Its settings, and the shared Spellbook configuration. Then it leaves the Aether.

  The process-wide spell id registry, the Crystallizer and the Aether are only borrowed, and let go of.
- **Used by, and uses:** Owned by the Aether. Used by Spellbook, Conduit, ConduitWard, Meld, clusters, Crystallizer,
  MutationResearch, Nexus and DevOps. Uses the Aether, Spellbook, Binding Pipeline, Conduit, Creations, DevOps
  Control Plane, Transaction Admission Plane and Crystallizer. A program that finds a world only borrows it. Nexus
  never hands one out (D44).
- **How we'll know:** posture kept after a second conjure; second spell at an address refused; duplicate name
  refused; end in order, with a failing conduit; the same name used again.
- **Known differences:** the end of a world beside the end of the Aether, under the Aether Singleton.
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** none.
- **Why:** `decisions/INDEX.md`, D3, D7, D44 and D84; #403 and #496.

### Component: Logging and Initialization Helpers

- **Signed off:** Not yet.
- **Job:** Gives every part one way to log, to what the program gave, and silence until then. It also makes the ids
  of runtime objects (ULIDs: ids that begin with the time). It writes no log files of its own (*recovered*, read).
- **Promises:**
  - Melder logs nothing until the program attaches a logger or switches automatic logging on (*recovered*, read).
  - For each object it asks the program's channel resolver, else takes the default logger, else stays silent
    (*recovered*, read).
  - A resolver that raises is passed over without a word, for the default logger or silence (*recovered*, run).
  - Only a channel logger masks a message. A standard logger gets it as it is (*recovered*, read).
  - An id is never handed out twice from one batch, and a forked child starts a new one (*recovered*, read). Ids of
    different milliseconds sort by time; ids of one millisecond have no order (#360).
- **What people see:** `enable_logging()` with an incomplete setup raises `RuntimeError`, and the logger in use
  stays (*recovered*, read). A thing that isn't a logger raises `TypeError` when it's given (*recovered*, read).
- **Always holds:** One logger provider in a process, owned by the Aether (*recovered*, read). The id maker keeps a
  small state for each thread at module level, an exception that the owner accepted (#360).
- **Threads:** One provider for all threads, changed under its lock. A logger wrapper has no lock; the logger behind
  it handles threads. Ids: each thread has its own batch, and no lock is taken (*recovered*, read).
- **Cleanup:** The Aether ends the provider after the services. It lets go of the resolver and the default logger,
  and doesn't end them. Each object ends its logger wrapper last, and the wrapper calls the logger's `cleanup()`
  when it has one (*recovered*, run). A thread's id batch goes with the thread (*recovered*, read).
- **Used by, and uses:** Used by every part. The provider tells the Crystallizer its switches while a world is
  recorded (*recovered*, read).
- **How we'll know:** silence by default; each path of choosing a logger; the level and cleanup of a given logger,
  as the owner answers; ids unique across threads and a fork, and in time order.
- **Known differences:** none for the signed lines. The cleanup and level of a given logger are open questions.
- **Made with:** as the whole system (D59, D61, D63). The id maker: one batch for each thread (#360).
- **Details:** none.
- **Why:** #360 and #314 (where Melder should log is still to be worked out).

### Component: String Enum Value and Persistence Compatibility

This entry also covers **Enum Names and Recorded Terminal Intent**. Both are too small for their own.

- **Signed off:** Not yet.
- **Job:** Melder's choices are enums. A caller or a saved record may write a choice as plain text. Records of
  earlier versions stay readable (*recovered*, read).
- **Promises:**
  - Where a call reads a choice by its name, upper and lower case count alike. An unknown name raises `ValueError`,
    and so does a member of another enum (*recovered*, run).
  - A member of a text enum equals its text, and so also a member of another enum with the same text. Code that
    tells families apart checks the type (*recovered*, run).
  - "Ended" has one name, `CLEANED`. A record that says `cleaned` is still read, and a load doesn't build again a
    service that was recorded as ended (*recovered*, read).
  - Values that older records and pickles hold are still accepted (*recovered*, read).
- **What people see:** `ValueError` that names the choices (*recovered*, read).
- **Always holds:** The names of the members don't change with their values (*recovered*, read).
- **Threads:** Members never change. Nothing needs a guard (*recovered*, read).
- **Cleanup:** Nothing to end. The lookup of names keeps a few answers for the process, and none of them holds an
  object of the program (*recovered*, read).
- **Used by, and uses:** Used by every part that takes or records a choice. Uses nothing (*recovered*, read).
- **How we'll know:** names in any case; another family refused; old records and pickles read; a recorded-ended
  service stays unbuilt.
- **Known differences:** none.
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** none.
- **Why:** not written down.

### Component: Storage Folders

- **Signed off:** 2026-12-28, #488, what it says of the folders. The other lines aren't signed yet.
- **Job:** Says where everything that Melder stores lies: a cache folder for what can be made again, and a data
  folder for what people saved. It saves and loads nothing itself (#488).
- **Promises:**
  - Melder writes nothing inside its installed package (D66).
  - `MELDER_HOME`, one absolute path, moves both folders. A program can also set the place on the Aether's
    configuration, before its first world (#488).
  - The cache has a folder for each version of Melder, and in it one for each installed copy (D66). What people saved
    lies in one folder for all versions, with a folder for each profile (#488).
  - A version that finds no folder of its own makes it and deletes those of older versions, never a newer one. Two
    processes may do this at once. What can't be deleted waits for next time (D66).
  - A version that isn't made of numbers deletes nothing (*recovered*, read).
  - While a world exists, both folders stay where they are (#488).
- **What people see:** A relative `MELDER_HOME` lets the import go on without its cache; the first world raises and
  names it (#488).
- **Always holds:** It uses nothing of Melder but the version, so code that runs at import can use it (#488). A
  world's own setting for a cache folder names a folder inside Melder's cache folder (#488).
- **Threads:** No lock. A move replaces both paths in one step, and only while no world exists (*recovered*, read).
- **Cleanup:** It holds paths and no open file, so it has no cleanup. The Aether owns one and drops it. The loader
  at import makes its own (*recovered*, read). It closes every file that it opens (D64).
- **Used by, and uses:** Every part that saves or loads uses it, for both. Programs read it as
  `Aether().storage_folders` (#488).
- **How we'll know:** its checks in `tests_components_design.md`, and the checks of #488.
- **Known differences:** one finding about this part is held privately until repaired.
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** `src_architecture_design.md`, "Where Melder stores things".
- **Why:** `decisions/INDEX.md`, D66 and D69.

### Component: Utilities

The context documents have no component of this name.

- **Signed off:** Not yet.
- **Job:** Small building blocks that several parts share. They hold no world state. Locks and gates that belong to
  one part, such as those of a meld, are in that part's entry (*recovered*, read).
- **Promises:**
  - The cleanup base: `check_cleaned()` raises after the end, and `using_cleanup()` ends exactly once. A user's own
    subclass of it can be bound (*recovered*, read).
  - The elastic pool never limits how many objects are in use. It keeps returned ones by recent demand, and lets
    the extra ones go when demand falls (*recovered*, read).
  - The weak containers hold their values weakly and never keep one alive. The weak dictionary holds its keys
    strongly (*recovered*, read).
  - A `SafeGuard` takes several locks in one fixed order, whatever order they are named in (*recovered*, read).
  - The public error types are on the root, as the errors a user can catch (the owner, 2026-07-19).
- **What people see:** A dead entry of a weak container raises `DeadReferenceError` until it's pruned (*recovered*,
  read).
- **Always holds:** No utility keeps state for the whole process that holds an object of the program after the
  Aether has ended (D64, #492).
- **Threads:** Pools and weak containers are one for all threads, with their own locks. A `SafeGuard` is used by one
  thread, once. Two threads that clean the same object at once is the caller's mistake, unless the part says that it
  keeps them apart (*recovered*, read).
- **Cleanup:** Whoever builds a utility object owns and ends it. A pool's end destroys what lies idle and nothing
  that is in use. A weak container's end fires its callbacks, and raises their errors together afterward. A
  `SafeGuard` releases its locks when its block ends, not at its cleanup (*recovered*, read).
- **Used by, and uses:** Used by every part. Uses only Logging, and the spell types that two errors describe. Some
  utilities have no user inside the package today: the weak list and set, `FastSwitch` and `TicketFlag`
  (*recovered*, read).
- **How we'll know:** cleanup twice; pool grows and shrinks; weak values freed; two guards with opposite order don't
  lock each other out; each public error imports from the root.
- **Known differences:** the root lacks `StorageFolderError` (under Public API and Runtime Guardrails).
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** none.
- **Why:** not written down.

### Component: Build Assets

The context documents have no component of this name. Packaged Hardcopy Documents is one of the three assets.

- **Signed off:** Not yet.
- **Job:** Three generated tables that ship with Melder: its own classes, which `bind` refuses; descriptions of its
  classes for agents; and the packaged documents. They are made on a developer's machine, never in a user's process
  (*recovered*, read).
- **Promises:**
  - The files are made by one runner and committed. Nobody edits one by hand (*recovered*, read).
  - A check in the build refuses files that don't fit the source or the version (*recovered*, read).
  - Import works with no writable folder. The class list and the descriptions are unpacked once into Melder's cache
    folder (D66); a missing, broken or foreign cache is made again without an error (*recovered*, read).
- **What people see:** A class of Melder's own that somebody binds is refused (*recovered*, read).
- **Always holds:** The class list comes from the source, so a new class is on it after the next build
  (*recovered*, read).
- **Threads:** Loaded at import or first use, then only read (*recovered*, read).
- **Cleanup:** Fixed data for the life of the process. Nothing to end (*recovered*, read).
- **Used by, and uses:** Used by Binding Pipeline (the refusal), the class describer behind Nexus's views, and the
  packaged documents. Uses Storage Folders (*recovered*, read).
- **How we'll know:** the build check fails on a stale file; import with a read-only cache folder; a broken cache
  file; a bind of one of Melder's classes.
- **Known differences:** none.
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** none.
- **Why:** not written down.

## Evidence

Head of `central_features`: fe92047fd, 0.2.8431. Runs were small probes on a free-threaded 3.14 build.

**Public API.** `__init__.py` 51-174 (imports, `Aether()`), 178-207 (warnings), 211-284 (`__all__`). Run: import
under 3.13 fails with `NameError` in `asset_management_system.py` 126; on a build that isn't free-threaded, the
warning and then a good import. No `from melder import` in `src/melder`. `pyproject.toml`: `requires-python >=3.14`,
`pip>=26.3`. `docs/api.toml` "errors"; `storage_folder_error.py` and `crystallizer_cache.py` 190-205.
`tests/unit/melder/test_package_public_surface.py`. #496 "What must stay true".

**Documents.** `system_document_view.py` 295-380, 506-552, 907; `protocol_crafter.py` 328-382, 482-559. Run: no
document payload module loaded after import; `available` and `verify()` true for all four; `KeyError` for an unknown
section.

**Aether.** `aether.py` 141-155, 202-282 (order), 329-396 (end), 1145-1209 and 1246-1296 (refusals), 1376-1413 and
1657-1713 (births), 2070-2217 (lookups), 2606-2643. `aether_configuration.py` 74-116. Runs: no world after import;
`count_root_conduits()` makes "default", a named missing world raises; with a `close` that sleeps, a world's end on
one thread and `Aether().cleanup()` on another (the second returned at 0.3 s, the first finished at 1.0 s and
raised `RuntimeError`); with a Crystallizer cleanup made to raise, Nexus and MutationResearch stay live and the next
Aether returns all three old services.

**AethericFrame.** `aetheric_frame.py` 173-250, 275-300 (end), 330-349 (order), 364-449, 819-908 (settings),
1017-1110 (addresses); `conduit_cloud.py` 209-254, 292-300; `spell_id_registry.py`, `lookup_container.py`. Run: an
unconjured Book left after `find_frame("w").cleanup()`; `SpellIdCollisionError` for its class in the new world, and
a good bind once the old Book was cleaned.

**Logging.** `aether_utility_system.py` 158-184, 411-495; `safe_logger.py` 135-141 (`setLevel`), 160-172 (cleanup),
345-390 (no mask for a standard logger); `conduit.py` 880-884, 904-908; `ulid_factory.py` 81-224. Runs: a logger at
`ERROR` is at `INFO` after `attach_logger`; a shared channel logger's `cleanup` counted 0 after a child scope ended,
3 after its root, 4 after its world; a raising resolver gave the default logger. The wrapper's own description says
that it calls that cleanup. The components context doc says that masking can't be bypassed; the standard-logger
branch ignores it.

**Enums.** `general_helpers.py` 73-126; `existence.py`, `conduit_state.py`, `recorded_unit_state.py`. Run: name in
capitals read; a `Permissions` member refused for `Existence`; `ConduitState.CLEANED ==
RecordedUnitState.CLEANED`; `RecordedUnitState("cleaned")` gives `CLEANED`. Tasks of 2026-11-01 on the enum names.

**Storage Folders.** `storage_folders.py` 76-282; `asset_cache.py` 143-251; `spellbook.py` 1225-1231;
`aetheric_frame_configuration.py` 264-288. One more run is in the private folder.

**Utilities.** `cleanable.py` (class docstring and 94-157), `abstract_elastic_pool.py`, `safeguard.py` 112-251,
`weak_concurrent_dict.py` (class docstring). Users counted by search of the imports in `src/melder`.

**Build assets.** `_build_asset_runner.py` 189-361; `bind_guard.py`, `agent_documentation.py`, `asset_cache.py`
143-251; `.github/workflows/build-src-assets.yml` 29-31 and `build-distributions.yml` 57.
