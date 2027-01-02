# Foundations: draft for the whole design (#663)

**Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
already; lines marked *recovered* are not.

## For src_architecture_design.md

### Main parts

A **world** below is one AethericFrame: a separate set of conduits, names and spells inside one process.

- **Public API and Runtime Guardrails** is `import melder`: the public names, the start of the Aether, and the
  warning about an unfit Python (*recovered*, read).
- **Packaged Hardcopy Documents And Public Helper Exports** ships Melder's own context documents and an agent skill
  inside the package, so that agents can read them without a world, and `ProtocolCrafter` (*recovered*, run).
- **Aether Singleton (Global Runtime)** is the one root of a process. It makes and finds worlds, owns the services
  and the process-wide settings, and ends the worlds and the services (*recovered*, read).
- **AethericFrame Services** is one world: its roots, their names, the clusters, the spell addresses, its settings,
  and the parts that watch over changes in it (*recovered*, read).
- **Logging and Initialization Helpers** is how every part logs to what the program gave, and how runtime objects
  get their ids (*recovered*, read).
- **String Enum Value and Persistence Compatibility**, with **Enum Names and Recorded Terminal Intent** (one entry):
  Melder's choices are enums whose values are plain text, and old records stay readable (*recovered*, read).
- **Storage Folders** says where everything that Melder stores lies. It uses nothing else of Melder, so code that
  runs at import can use it. Each part keeps its own saving, loading and cleanup (#488).
- **Utilities** are the small building blocks that parts share: the cleanup base, locks, the elastic pool, weak
  containers, helpers and error types (*recovered*, read).
- **Build Assets** are tables generated from the source and shipped with it: Melder's own class list, the class
  descriptions for agents, and the packaged documents (*recovered*, read).

### Who may use what

Every part that saves or loads asks Storage Folders for its folder, for both. No part works out a folder itself
(#488).

- Programs, and packages built on Melder, import from the package root. Melder's own parts never do: each imports
  from where a thing lives (*recovered*, read).
- Every part may use Logging and the Utilities. The Utilities use no runtime part, but for the logger helper and the
  missing-input error, which words itself from the compiler's and the Book's data (*recovered*, read).
- Only the Aether makes and ends the services and the registry of worlds (*recovered*, read). Whoever ends the Nexus
  on its own and goes on with the program has broken it (#504).
- The Aetheric Mediator, which the Aether owns, knows nothing about the Aether (D24).
- A world that somebody finds through the Aether is borrowed. It grants no lease (*recovered*, read).

### What holds everywhere

- Melder needs Python 3.14 or later (*recovered*, read), and no other package (D49). *Not built yet:* #407.
- Whatever a part holds ends when its scope ends, in a fixed order. What is only borrowed is let go of, and not
  ended (D57, D64). *Not kept today:* a borrowed logger is ended (Logging), and a pool's end can leave objects that
  nothing destroys (Utilities). Whether what a program hands in counts as borrowed is open question 1.
- A cleanup called again after it has finished does nothing; the fast switch fails then instead. A kept reference to
  a pooled child conduit or spell space that was handed out again is the exception: it acts on the new holder's scope
  (M16, F54). A call that needs a live object raises afterward, sometimes with an internal `AttributeError`; the
  elastic pool doesn't raise (*recovered*, run).
- The plan caches and the frame-name cache are released when the Aether ends (#492). The Crystallizer's analysis
  caches keep module names and paths after it (P17), and the other name lookups keep texts as they were passed
  (*recovered*, run).
- Melder logs nothing until the program asks for it (*recovered*, read).

### Open questions: Foundations

1. **Is what a program hands to Melder still the program's?** Case: a logger at `ERROR` or `DEBUG` is set to `INFO`,
   and the Aether ends a settings object that the program made, as a world ends a shared Spellbook configuration that
   the program made (run). D57 already says that a borrowed logger isn't ended. *Proposed:* yes: Melder ends none of
   them, and leaves a logger's level as it is.
2. **May a program's logger make Melder's calls fail?** Case: a log handler of the program's own raises when it
   can't write. `root.cleanup()` raises, nothing in the root is disposed, and the root stays registered; `link()`
   raises although the link is made (run). Python's own handlers catch their errors. *Proposed:* no. Melder catches
   what the logger raises, says so once as a Python warning, and goes on (D57).
3. **Should the end of a world or of the Aether raise what failed?** Case: a pool's `close` raises at shutdown, and
   `Aether().cleanup()` returns as usual; with logging off nothing shows it (run). `root.cleanup()` raises the same
   failure. *Proposed:* yes: end everything, then raise the failures together (D57).
4. **Should a second `Aether().cleanup()` wait for the first?** Case: two threads shut down, and the second returns
   while disposals still run, so the program may exit (run). *Proposed:* yes, it waits until the first is done.
5. **Which calls of a found world and of the Aether are public?** Case: the guide ends a world with
   `md.Aether().find_frame("ops").cleanup()`, and a load's error names `.conduit_cloud.delete_cluster(...)`. The
   world object also registers roots, claims addresses and hands out its gates, and the Aether's load calls hold back
   other threads' binds. *Proposed:* of a world, `cleanup`, `conduit_cloud` and `shared_spellbook_configuration`.
   The load calls are Melder's own, and nothing is promised about the world's settings class on the root.
6. **What else belongs on the root, and which utilities are public?** Case: the type of the incident records that an
   agent gets isn't on the root, nor is the error that `flush_checkpoint` raises. The utilities epic of 2026-07-19
   recommends exporting the lock guard, switches, weak containers, helpers and all 11 error types, and a note of
   2026-08-01 calls that the owner's ruling. *Proposed:* the errors that public calls raise and the records that they
   return join the root, and no other utility does, nor the empty and cancellation errors. This changes the ruling.
7. **What does `ProtocolCrafter` promise?** Case: removing `IOld` also removes the constant, the function and the
   next class's decorator after it. A `tuple[int, ...]` comes out as `Tuple[int, '...']`, and an int-enum default
   gives code that doesn't parse (run). *Proposed:* it removes only that protocol, and what it writes parses and says
   what the source says. Each of these is a defect with a ticket.
8. **What must a program's channel logger offer?** Case: a logger with the five levels, `setLevel` and `mask_log` is
   refused, because Melder asks for 56 members, 17 of them private names (run), and calls only a few of them.
   *Proposed:* ask for what Melder calls, and publish that shape; a Book, Nexus or a Rift refuses anything else, as
   the other ways in do. #313 waits for another system's logger, so this may move.

## For src_components_design.md

### Component: Public API and Runtime Guardrails

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** The one place that a program imports from. It gathers the public names, starts the Aether and warns about
  an unfit Python. It adds no behavior of its own (*recovered*, read).
- **Promises:**
  - Melder is one package with one release. The core and the three services come together (D58).
  - Importing Melder builds the Aether, and no world (#496).
  - The root exports what a program builds and works with, enums and descriptors, `ProtocolCrafter`, the ids, the
    cleanup base and the errors to catch. What other objects hand out, such as a found world, its conduit
    cloud, the storage folders and the Aetheric Mediator, is reached through them (*recovered*, read).
  - A name on the root is the same object as at its own place, not a copy or a wrapper (*recovered*, read).
  - Nothing public is promised to stay until the interface is stable, after 0.4. A break is in the release note (D60).
  - Installing needs Python and nothing else (D49). *Not built yet:* #407.
  - Importing can write two cache files into Melder's cache folder. The first start of a version also deletes the
    cache folders of older versions, never a newer one (D66; that an import does it is *recovered*, run).
  - Importing succeeds without a usable cache: a missing or unwritable folder, cache files that can't be decoded,
    or a relative `MELDER_HOME` (*recovered*, run).
  - Importing reads no document text and no page of the agent skill (*recovered*, read).
  - Not promised: any name at the root that isn't in `__all__` (*recovered*, read).
- **What people see:** On a Python that isn't free-threaded, a warning, and the import goes on (*recovered*, run).
  Below 3.14, the package can't be installed. Run from source there, the import fails with a `NameError` before any
  warning (*recovered*, run).
- **Always holds:** No part of Melder imports from the root (*recovered*, read).
- **Threads:** It runs once for the process, under Python's import lock. Nothing changes it later (*recovered*, read).
- **Cleanup:** It holds names and plain package facts, for the life of the process. There is nothing to end. What it
  started is the Aether's, and ends with `Aether().cleanup()` (*recovered*, read).
- **Used by, and uses:** Used by programs and by packages built on Melder. Uses the public names of every part, and
  starts the Aether (*recovered*, read).
- **How we'll know:** every listed name imports and is the same object; no world after import; import with no usable
  cache; the warning on a build that isn't free-threaded; install with no other package (#407).
- **Known differences:**
  - #407: `pip` is still required.
  - Two errors that public calls raise aren't on the root (*recovered*, read; `StorageFolderError` is A9):
    `StorageFolderError`, an `OSError`, from `flush_checkpoint`, `save_formation`, `reload_newest_checkpoint`,
    `reload_formations_from_external` and a bootstrap start; and the room drain's time-out, a `RuntimeError`, from
    `close_and_wait_rift`.
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** none.
- **Why:** `decisions/INDEX.md`, D49, D58, D59 and D60.

### Component: Packaged Hardcopy Documents And Public Helper Exports

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** Carries inside the package what agents read about Melder: its architecture, components and source graph.
  It exports `ProtocolCrafter`. It doesn't change the runtime. The root's configuration classes
  belong to the Aether (*recovered*, read).
- **Promises:**
  - `__architecture__`, `__components__`, `__graph_network__` and `__graph_details__` can be read with no world; the
    last two are two views of one document and one graph (*recovered*, run).
  - Their text is loaded at the first read, not at import (*recovered*, run).
  - A caller can take the list of sections, a search, one whole section or the whole text. The bounded reads are a
    reader's chunks, `head` and `tail` (*recovered*, read).
  - `verify()` says, when called, whether the shipped text is still the one that was built (*recovered*, run).
  - A document that failed its check at build raises with the reason when its text is asked for. Its list of
    sections is empty, so `section`, `cite` and `stream` raise `KeyError` without the reason (*recovered*, run).
  - `ProtocolCrafter` writes only into the file or folder that the caller names. Adding or removing a protocol
    writes the whole file anew. Not promised: that the rest of the file stays as it was (*recovered*, run).
- **What people see:** An unknown section or graph node raises `KeyError`; the calls that list edges or neighbours
  answer nothing for an unknown node (*recovered*, read).
- **Always holds:** The text is that of the last build, not of the working tree, and all of it ships. A document
  that doesn't match its index ships as unavailable, and neither the build nor its check fails (*recovered*, run).
- **Threads:** One view for all threads; two first readers may load twice, and neither sees half a table. A reader
  keeps a position and is for one thread. A crafter has its own lock; two crafters on one file aren't kept apart
  (*recovered*, read).
- **Cleanup:** The views hold their text for the life of the process; the Aether's end doesn't drop it. A reader and a
  crafter are the caller's. A crafter's `cleanup()` runs once, and its calls raise
  `RuntimeError` afterward (*recovered*, run).
- **Used by, and uses:** Used by agents and programs. Uses Build Assets. It uses no world (*recovered*, read).
- **How we'll know:** read with no world; no document text loaded after import; `verify()` is true in the built
  package; a failed document raises; the crafter touches only the named file.
- **Known differences:** (*recovered*, run; U1, U2, U5)
  - Streaming a section gives one line of the next when exactly one line is left over.
  - Removing a protocol takes what follows it, up to the next class at the margin or `@runtime_checkable`.
  - From a source file some annotations come out wrong, and from a class an int-enum default gives code that
    doesn't parse.
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** "Details: Packaged Hardcopy Documents And Public Helper Exports" below.
- **Why:** not written down.

### Component: Aether Singleton (Global Runtime)

- **Signed off:** 2026-12-29, #492, the lines marked (#492), approved with the plan of wave 5 of #497. The rest of
  the entry isn't signed yet.
- **Job:** The one root of a process. It makes and finds worlds, owns the process-wide services and settings, and
  ends them. It decides when a world is made, which spell id setting holds, which home a configuration may set, and
  the order of the end. It builds no objects and checks no spells. Of a world's own data it writes only the shared
  Spellbook configuration (*recovered*, read).
- **Promises:**
  - The two caches of compiled plans that the process shares are released at the end of the Aether, and so is
    the cache of names that holds classes of the program. A restart in the same process takes longer for it (#492).
  - There is one Aether at a time, and `Aether()` gives it (*recovered*, read).
  - The services are set up in one order: Aether, Crystallizer, MutationResearch, Nexus, and then worlds (D39).
  - Spell ids are kept in one registry for the process, or one for each world, as configured. The first world born
    settles which, whoever makes it (D7). While any world lives, this setting holds and no configuration moves the
    home; `use_home` still does (Storage Folders). After the last has ended, others can be installed, and the next
    first world seals them again (*recovered*, run).
  - While a world exists, `configure` and `activate` refuse another spell id setting or another home for Melder's
    files (*recovered*, read).
  - A world is made by the first Spellbook, room or load that names it, and "default" also by a lookup of a conduit
    in it or of its conduit cloud; such a lookup in another missing world raises. `find_frame`, `get_frame` and
    `list_frame_names` never make a world (*recovered*, run).
  - Finding a world that exists never waits for a load. Making one on another thread waits 30 seconds at most, and
    is then refused (D37).
  - After `cleanup()`, a program can begin again. Each Spellbook stays with the Aether it was built with, and a
    world that is ended from above ends completely (#496).
  - A Book that never conjured isn't ended with the Aether (*recovered*, run; #496 left it so).
  - A conduit that a lookup gives is borrowed (*recovered*, read). Not promised: the order of the ids and names in
    the root listings.
- **What people see:**
  - On an ended Aether most calls raise `RuntimeError`; its logger, the load release and worker calls, and
    `cleanup_aetheric_frames()` raise `AttributeError` (*recovered*, run).
  - A Book made before the end, and never conjured, can't bind, conjure or clean up (*recovered*, run).
- **Always holds:** At most one world of a name (*recovered*, read). Two worlds born at the same moment claim their
  names under the Aether's one identity, and so share those claims; kept by the owner (2026-12-19, #209).
- **Threads:** One object for all threads. One lock serves its making, its end, the list of worlds, new Spellbooks
  and `with md.Aether():`. Once a world exists, finding it and looking up its conduits by id take no lock
  (*recovered*, run).
- **Cleanup:** It owns the worlds, the services and the registries. `Aether().cleanup()` ends them once, in this
  order (*recovered*, read):
  1. The load gate and the Mediator, so that whoever waits is woken.
  2. Each world. One that fails is logged, and the next one is ended.
  3. Managed objects' registry, spell id registry, installed packages, Crystallizer, MutationResearch, the installed
     settings, Nexus, the logger provider.
  4. The process-wide caches, and its own logger last.

  A second call returns at once, also while the first still runs. The storage folders are let go of. Settings that
  were replaced are let go of, not ended; the installed ones are ended, also when the program made them
  (*recovered*, run).
- **Used by, and uses:** Used by programs (settings, logger, lookups, the services, its end), AethericFrame,
  Spellbook, SpellCompiler, ConduitWard, Meld, Crystallizer, MutationResearch and Nexus. Uses AethericFrame, the
  Aetheric Mediator, Conduit, ConduitWard, Creations, Binding Pipeline, SpellCompiler, DevOps Control Plane,
  Transaction Admission Plane, the three services, Storage Folders, Logging and the Utilities. The load calls are
  public, and only the Crystallizer uses them (*recovered*, read).
- **How we'll know:** #492's check; order of setup and end; settings refused while a world exists; lookups that make
  no world; a second run in one process; the error after a service was ended.
- **Known differences:** none for the lines marked (#492). For the rest:
  - D62, D57: while one thread ends a world, another thread's `Aether().cleanup()` returns before that world is
    done, and the first thread gets "Crystallizer has already been cleaned" (run; A2).
  - D57: a service that fails to end stops the end there. The later ones and the Aether's logger aren't ended, and
    the next Aether hands out the old services; a failed start leaves its services the same way (run; A3).
  - D62: a Spellbook or world made while the Aether ends can raise `AttributeError`. `activate` checks and applies in
    two steps, so a `configure` from another thread in between is applied, never activated (forced order, run; A4, A17).
  - D57: settings that the Aether made itself are never ended once others replace them (run; A19).
  - D57: a `KeyboardInterrupt` while a load waits for open changes leaves the system held (run; A15).
  - #520: a failed load leaves its saved settings on an Aether that had none (D73).
  - D59: the Aether writes a world's shared configuration (`hld.md`, "Where the borders leak", place 9), and many
    parts read the Aether's private fields as their way in (read). No ticket.
  - D37: while a load into one named world runs, another world is made at once (run; change control, question 5).
  - #496: a world doesn't always end completely. An object still being built is never closed (M13), a logger that
    raises leaves a root half ended (A11), and the end can deadlock (A22).
  - D21: a root's end can wait 30 seconds for a rebuild of one of its spells, not one (run).
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** "Details: Aether Singleton (Global Runtime)" below.
- **Why:** `decisions/INDEX.md`, D64 and its note of 2026-12-29. Built in Melder 0.2.8367. For the other lines:
  D7, D24, D37 and D39.

### Component: AethericFrame Services

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** One world: it holds the root conduits and their names, the clusters, which spell holds which address, the
  settings that say what kind of world it is and what it refuses, and the parts that know what is valid and what
  changed. It resolves nothing, and is meant to link to no other world (*recovered*, read; see the cluster below).
- **Promises:**
  - The first conjure settles whether the world is dynamic. A later wish for the other isn't an error (D3).
  - The world's settings are then fixed. A program's later `configure_aether_frame` that names one raises, also
    with the same value (*recovered*, run). Settings that Nexus or a load brings are ignored with a warning when
    they differ (*recovered*, read).
  - Unset, a world is automatic, not AI-native, closed to rooms, shares no configuration and caches. Of its switches
    only the one that turns mutation windows off is set, and a change waits 30 seconds (*recovered*, run).
  - One address has one active spell in a world (D84). A second active spell at a taken address is refused, in any
    Book, with a `RuntimeError` that names the address and the holder (*recovered*, run).
  - A name belongs to one live root or named child conduit of a world (*recovered*, read). Not promised: that a
    conduit found by name stays that scope. A child that ends goes back to its pool, and may come out again under
    another name (*recovered*, run).
  - Ending a world, with `Aether().find_frame(name).cleanup()`, ends everything it holds (#496). The name can be
    used again (*recovered*, run).
  - At the end of a frame or of the Aether, a borrower ends before its lender, so a consumer is closed while what it
    uses is still open. In a ring, one of them closes after what it uses (#403).
  - A world's end doesn't raise what fails inside it: a failing conduit or cluster store is only logged, and with
    logging off goes unseen. The rest of the world is still ended (*recovered*, run).
  - A Book that never conjured isn't ended with its world. It can't bind or conjure afterwards; its own cleanup
    works. With process-wide spell ids its ids stay taken until it is cleaned up; with ids for each world they go
    with the world (*recovered*, run).
- **What people see:** `find_frame` gives `None` for an ended world, and `get_frame` raises (*recovered*, read). A
  warning about ignored settings is seen only through a logger given to the Aether (*recovered*, run). A meld still
  building when its world ends raises an internal `AttributeError`, and what it built is never closed (run; M13).
- **Always holds:** One spell id registry for each world or for the process (D7). The world's settings are bound
  once (*recovered*, read).
- **Threads:** One object for all threads, with one lock for its own lists, which its end holds throughout. The
  parts inside guard themselves. Settling a new world takes two steps (*recovered*, read).
- **Cleanup:** The world owns what is below. It is ended by the Aether's end or by its own `cleanup()`, once, in
  this order (*recovered*, read):
  1. Its root conduits, borrowers first. Each ends its scopes, objects and Book.
  2. Its lists of names and spells, and its own spell id registry when it has one.
  3. The named conduits and the clusters.
  4. The check states, the control plane, the record of who is linked to what, the address list, the count of
     running checks.
  5. While recording is on, it leaves the record. Then its settings and the shared Spellbook configuration end,
     also one that the program made, and it leaves the Aether.

  The process-wide spell id registry, the Crystallizer and the Aether are only borrowed, and let go of.
- **Used by, and uses:** Owned by the Aether. Used by Spellbook, Conduit, ConduitWard, Meld, clusters, Crystallizer,
  MutationResearch, Nexus and DevOps. Uses the Aether, Spellbook, Binding Pipeline, Conduit, Creations, DevOps
  Control Plane, Transaction Admission Plane and Crystallizer. A program that finds a world only borrows it. Nexus
  never hands one out (D44).
- **How we'll know:** posture kept after a second conjure; second spell at an address refused; duplicate name
  refused; end in order, with a failing conduit; the same name used again.
- **Known differences:**
  - D62: ending a world can deadlock against another world that is open to rooms while it conjures, ends a root, or
    makes or ends a named child; later new Books and rooms then wait for good (run; A22).
  - D3: two first conjures of a new world, one dynamic and one not, can fail the dynamic one (run, gap widened; A6).
  - D44: one call of Nexus hands out the world itself (read; N5).
  - #403: an object in a cluster's store is closed after all roots, so also after its lender (read; noted on #403).
  - A sharing cluster takes a conduit of another world and lends across the two, against the signed line of
    2026-11-07 that links and loans stay inside one world (run; K13).
  - A wait limit of not-a-number is accepted, and the next conjure then cleans the world's own settings (run; A5).
  - With linking off, a sharing cluster still links its members, and `sever_link()` is refused, although the setting
    says that severing never is (run; B13).
  - D59: other parts read the world's private fields, and its cluster directory writes a cluster's private counter
    (read). D61: each caller reads the switches and decides what a world refuses, and they differ (read). No ticket.
  - The cluster directory's own `cleanup()` is public; on a live world it stops new roots and named children (run; A7).
  - #496: a world's end doesn't always end everything: an object still being built (M13), a root whose logger raises
    (A11), and the deadlock above (A22).
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** "Details: AethericFrame Services" below.
- **Why:** `decisions/INDEX.md`, D3, D7, D44 and D84; #403 and #496.

### Component: Logging and Initialization Helpers

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** Gives every part one way to log, to what the program gave, and silence until then. It decides which logger
  each part gets, and sets that logger to Melder's level, `INFO`; it calls the logger's `cleanup()` when a holder
  ends (see Cleanup). It also makes the ids of runtime objects (ULIDs: ids that begin with the time). It writes no
  log files (*recovered*, run).
- **Promises:**
  - Melder logs nothing until the program attaches a logger or switches automatic logging on. A logger given to the
    Aether serves the Aether's own messages only (*recovered*, run).
  - A logger handed in serves that part: a Book's the Book and its saved plans, `conjure`'s that root,
    `create_lesser_conduit`'s a child that is newly built (*recovered*, read).
  - With automatic logging on, each new object asks the program's resolver, and takes the default logger when there
    is no resolver, or it raises or answers with something that isn't a logger. A resolver that answers `None` means
    silence. What exists already stays silent (*recovered*, run).
  - A logger is the standard library's `Logger`, or an object with all 56 members of Melder's channel shape, 17 of
    them private names (*recovered*, run).
  - Only a channel logger masks a message. A standard logger gets it as it is (*recovered*, read).
  - `new_ulid()` and `ULID_Factory` are public. An id gives back its time and its random part (*recovered*, read).
  - An id is never handed out twice from one batch, and a forked child starts a new one (*recovered*, read).
  - Ids of different milliseconds sort by time; ids of one millisecond have no order (#360).
  - Not promised: which calls write a record, its words or its level (#313 is open) (*recovered*, read).
- **What people see:**
  - `enable_logging()` with an incomplete setup raises `RuntimeError`, and the logger in use stays (*recovered*,
    read).
  - A thing that isn't a logger raises `TypeError` at `attach_logger`, the Aether's settings and `conjure`. A Book,
    Nexus or a Rift given one works on in silence (*recovered*, run for a Book).
  - A standard logger gets the message and an error's traceback, and nothing else: every record names Melder's own
    adapter as its source (*recovered*, read).
  - What a program's logger raises isn't caught: `link`, `sever_link`, `set_new_policy` and `create_lesser_conduit`
    raise after they have taken effect (*recovered*, run).
- **Always holds:** One logger provider in a process, owned by the Aether (*recovered*, read). The id maker keeps a
  small state for each thread at module level, an exception that the owner accepted (#360).
- **Threads:** One provider for all threads, changed under its lock; the switches change in several steps, and an
  object made meanwhile can get no logger. A logger wrapper has no lock; the logger behind it handles threads. Each
  thread has its own batch of ids, and no lock is taken (*recovered*, read).
- **Cleanup:** The Aether ends the provider after the services; the provider lets go of the resolver and the default
  logger, and doesn't end them. Each object ends its logger wrapper last, and the wrapper calls the logger's
  `cleanup()` when it has one, drops what that raises, and then writes nothing (*recovered*, run). A thread's id
  batch goes with the thread (*recovered*, read).
- **Used by, and uses:** Used by every part. The provider tells the Crystallizer its switches while a world is
  recorded (*recovered*, read).
- **How we'll know:** silence by default; each path of choosing a logger; a logger that raises; the level and cleanup
  of a given logger, as the owner answers; ids unique across threads and a fork, and in time order.
- **Known differences:** (A11, A13, M22)
  - D57, D64: Melder ends a logger that it only borrows: when each object that holds it ends, and when the Aether's
    logger is replaced or the Aether ends (run).
  - D57: a logger that raises on every record stops a root's end where it ends its links: nothing of the root is
    disposed, it stays registered, and a second `cleanup()` does nothing (run).
  - D64: a child conduit back in its pool keeps the logger handed to it, also for its next user (run).
  - D59: the Aether, Nexus and the Crystallizer read the logger out of its wrapper, and parts read one another's
    logger field (read).
- **Made with:** as the whole system (D59, D61, D63). The id maker: one batch for each thread (#360).
- **Details:** "Details: Logging and Initialization Helpers" below.
- **Why:** #360 and #314 (where Melder should log is still to be worked out).

### Component: String Enum Value and Persistence Compatibility

This entry also covers **Enum Names and Recorded Terminal Intent**. Both are too small for their own.

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** Melder's choices are enums. A caller or a saved record may write a choice as plain text. Records of
  earlier versions stay readable (*recovered*, read).
- **Promises:**
  - Where a call reads a choice by its name, upper and lower case count alike. An unknown name raises `ValueError`,
    and so does a member of another enum. A room's incident status filter and a research lane's type take the exact
    word (*recovered*, run).
  - A member of a text enum equals its text, and so also a member of another enum with the same text. Code that
    tells families apart checks the type (*recovered*, run).
  - "Ended" has one name, `CLEANED`. A record that says `cleaned` is still read, and a load doesn't build again a
    service that was recorded as ended (*recovered*, read).
  - Values that older records and pickles hold are still accepted (*recovered*, read).
- **What people see:** `ValueError`: an unknown name lists the choices, a wrong type says what was expected. Spaces
  around a name aren't trimmed, so such a name is unknown (*recovered*, run).
- **Always holds:** The names of the members don't change with their values (*recovered*, read).
- **Threads:** Members never change. Nothing needs a guard (*recovered*, read).
- **Cleanup:** Nothing to end. The lookup of names keeps up to 64 answers for the process, each with the text as it
  was passed (*recovered*, run).
- **Used by, and uses:** Used by every part that takes or records a choice. Uses nothing (*recovered*, read).
- **How we'll know:** names in any case; another family refused; old records and pickles read; a recorded-ended
  service stays unbuilt.
- **Known differences:** D64: a text passed as a name can stay after the Aether's end (under Utilities).
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** none.
- **Why:** not written down.

### Component: Storage Folders

- **Signed off:** 2026-12-28, #488, what it says of the folders. The other lines aren't signed yet.
- **Job:** Storage Folders says where everything that Melder stores lies. It uses nothing else of Melder, so code
  that runs at import can use it. Each part keeps its own saving, loading and cleanup (#488). It deletes nothing
  but the caches of older versions (*recovered*, read).
- **Promises:**
  - Melder writes nothing inside its installed package (D66).
  - One environment variable, `MELDER_HOME`, holds one absolute path and moves both. A program can also set
    the folder on the Aether's configuration, before its first world. What's written while `melder` is imported
    follows `MELDER_HOME` only (#488).
  - The cache has a folder for each version of Melder, and in it one for each installed copy (D66). What people
    saved lies in one folder for all versions, with a folder for each profile (#488).
  - A version that finds no folder of its own makes it, and deletes the folders of older versions. It never deletes
    a newer one. Two processes may do this at once, and neither fails. What can't be deleted is left for the next
    time (D66). That is the first start of a newer version (*recovered*, read).
  - A version that isn't made of numbers deletes nothing (*recovered*, read).
  - Every file that Melder writes into these folders is written under another name first and then renamed into
    place, so that a reader sees the whole old file or the whole new one (*recovered*, read).
  - While a world exists, both folders stay where they are (#488).
  - Not promised: the names of the folders and files inside the cache folder (*recovered*, read).
- **What people see:**
  - A relative `MELDER_HOME` lets the import go on without its cache. The first world raises, and names it (#488).
  - When a folder can't be written, saving a checkpoint or a formation raises, and names the folder and
    `MELDER_HOME`. An automatic checkpoint that can't be written doesn't fail the change that set it off. The failure
    is logged. Melder's logging is off by default, so only a program that switched it on sees it (#488). The caches
    are skipped, and Melder runs on (*recovered*, read).
- **Always holds:** A world's own setting for a cache folder names a folder inside Melder's cache folder (#488).
- **Threads:** One object for all threads, without a lock. A move replaces both paths in one step (*recovered*,
  read).
- **Cleanup:** It holds paths and nothing else, so there is nothing to end. The Aether owns one and drops it; the
  loader that runs at import makes its own (*recovered*, read).
- **Used by, and uses:** Every part that saves or loads uses it, for both. Programs read it as
  `Aether().storage_folders` (#488).
- **How we'll know:** the checks of "Where Melder stores things" in `tests_architecture_design.md`, check 17 of
  Spellbook Core in `tests_components_design.md`, and the checks of #488.
- **Known differences:**
  - #488: `Aether().storage_folders.use_home(...)` moves both folders while a world exists, also to a relative path
    (run; A14).
  - #488: with a folder set on the Aether's configuration, a relative `MELDER_HOME` doesn't stop the first world
    (run; A23).
  - #488: a world's cache setting with `..` or a leading slash leads outside Melder's cache folder (F10), and a
    recorded one is applied as it stands (F9).
  - With no home folder on Windows, both folders land at the drive root, where other users can create them (F11).
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** `src_architecture_design.md`, "Where Melder stores things", and "Details: Storage Folders" below.
- **Why:** `decisions/INDEX.md`, D66 and D69.

### Component: Utilities

The context documents have no component of this name.

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** Small building blocks that several parts share. They hold no world state. Locks and gates that belong to
  one part, such as those of a meld, are in that part's entry (*recovered*, read).
- **Promises:**
  - The cleanup base: `check_cleaned()` raises after the end. `using_cleanup()` calls `cleanup()` once when its
    block ends; an error from it comes out, with the block's error as its context. A user's own subclass can be
    bound (*recovered*, run).
  - Melder doesn't call `cleanup()` on a bound object for being `Cleanable`: only the disposal names of the bind or
    the Book are called (*recovered*, run).
  - The elastic pool never limits how many objects are in use. It keeps returned ones by recent demand, and destroys
    the extra ones only as others are given back (*recovered*, run).
  - The weak containers hold their values weakly and never keep one alive. The weak dictionary holds its keys
    strongly (*recovered*, read).
  - The lock guard takes several locks in one fixed order, whatever order they are named in. It is no protection
    against code that takes the same locks without it (*recovered*, read).
  - The errors that a program can catch are on the root, but for those under Public API (*recovered*, read).
- **What people see:**
  - Until it's pruned, the entry of a freed value stays: the length counts it, `in` answers no, and reading the
    value raises `DeadReferenceError` (*recovered*, run).
  - `async with x.async_using_cleanup()` works only when the class has its own async cleanup. No Melder class has
    one, so it raises `NotImplementedError` and the object isn't cleaned (*recovered*, run).
  - After its end the elastic pool still builds a new object for a caller and takes returns (*recovered*, run).
- **Always holds:** No utility keeps state for the whole process that holds an object of the program after the
  Aether has ended, but for the name lookups' texts (*recovered*, run).
- **Threads:** Pools and weak containers are one object for all threads, with their own locks; a pool's hand-out
  takes no lock, a return takes one only when the pool resizes, and its counts aren't promised while threads use it.
  A lock guard belongs to one thread, and is used once unless made reusable. A weak container's end must not run
  beside other calls (*recovered*, read).
- **Cleanup:** Whoever builds a utility object owns and ends it. A pool's end destroys what lies idle and nothing
  that is in use. A weak container's end runs its callbacks and raises their errors together afterward. A lock guard
  releases its locks when its block ends. The fast switch can be cleaned only once (*recovered*, read).
- **Used by, and uses:** Used by every part. The rooms' workstation uses the weak dictionary, binding the weak
  cell, ConduitWard and the settings comparison the lock guard, and Meld the counting switch. Uses Logging and Build
  Assets; the missing-input error also reads Meld's, the compiler's and the Book's data. Without a user inside
  today: the weak list and set, the fast and ticket switches, the class-decorator helper, the cleanup protocol, the
  lineage-id composer, the empty-container error and the ULID readers, which are for programs (*recovered*, read).
- **How we'll know:** cleanup twice; pool grows, shrinks and ends; weak values freed; two guards with opposite order
  don't lock each other out; each public error imports from the root.
- **Known differences:** (M21, U8, A21)
  - D57: a pool's end can leave objects that nothing destroys: when a destroy raises, or one comes back meanwhile
    (run).
  - D57: a weak list's replaced entry and a weak set's old entries are dropped without their cleanup (run for the
    list). D62: a weak list's hook can run twice (run). A weak set can hold one object twice (run).
  - D64: the name lookups keep a program's text object after the Aether ends (run).
  - D59: compiled meld plans take objects straight from a managed pool's store, past the pool; the missing-input
    error records a running check through a private field of the world (read).
  - A room viewer's description of itself carries Melder's full path on the machine (F45).
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** "Details: Utilities" below.
- **Why:** not written down.

### Component: Build Assets

The context documents have no component of this name. Packaged Hardcopy Documents is one of the three assets.

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** Three generated tables that ship with Melder: its own classes, which `bind` refuses; descriptions of its
  classes for agents; and the packaged documents. It decides what Melder knows about itself at run time. Their
  builders run on a developer's machine, never in a user's process (*recovered*, read).
- **Promises:**
  - The files are made by one runner and committed. Nobody edits one by hand (*recovered*, read).
  - The build's check compares stamps, not content: the version, the shape of the list and a fingerprint of the
    inputs. It runs in CI and when distributions are built (*recovered*, run).
  - `bind` refuses Melder's own classes, all but those of the build tools (*recovered*, run).
  - Import works with no writable folder. The class list and the descriptions are unpacked once into Melder's cache
    folder (D66). A cache that is missing, can't be decoded, or was made by another interpreter or from another
    table is made again without an error (*recovered*, read).
  - The loader at import closes every file that it opens (D64).
- **What people see:** A class of Melder's own that somebody binds is refused (*recovered*, read).
- **Always holds:** The class list comes from the source, so a new class is on it after the next build
  (*recovered*, read).
- **Threads:** Loaded at import or first use, then only read (*recovered*, read).
- **Cleanup:** Fixed data for the life of the process. Nothing to end (*recovered*, read).
- **Used by, and uses:** Used by Binding Pipeline (the refusal), the class describer behind Nexus's views, and the
  packaged documents. Uses Storage Folders (*recovered*, read).
- **How we'll know:** the build check fails on a stale file; import with a read-only cache folder; a cache file that
  can't be read; a bind of one of Melder's classes.
- **Known differences:** F12: the cache folder is trusted like code. What lies there is loaded, and a damaged file
  is used.
- **Made with:** as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** none.
- **Why:** not written down.

## Details: Packaged Hardcopy Documents And Public Helper Exports

- A reader's budget for a chunk is 2 to 100 lines and 256 to 65,536 characters, and a longer line is split. `head`
  and `tail` take 2 to 100 lines. A budget outside these raises `ValueError`; nothing is clamped (*recovered*,
  read).
- A reader opened at a section reads on past its end; `stream` yields one section in chunks. Section names are
  headings or source paths. Not promised: that a name or line number stays across releases (*recovered*, read).
- A search ignores case and answers with sections, most matching lines first; an empty search raises `ValueError`
  (*recovered*, read).
- The graph says for each edge whether it was derived from the code or written by hand, with the reason. Guessed
  edges aren't shipped. It walks forward and backward, also several steps (*recovered*, read).
- From a class or object, `ProtocolCrafter` takes the class's own members, private ones too, and an instance's
  attributes, no dunders, and inherited ones only when asked. From a source file it takes public names only, nothing
  inherited, and only the attributes that `__init__` assigns directly (*recovered*, read).
- An instance without `__dict__` raises `TypeError`; from a class, cached properties are left out. It doesn't check
  what it writes: a module imports only from `typing`, and an added block brings no import (*recovered*, run).
- Removing a protocol that isn't there raises `ValueError`, and from a missing file `FileNotFoundError`. Adding a
  name that a class with bases already has raises `ValueError`; a missing file is made (*recovered*, read).

## Details: Aether Singleton (Global Runtime)

- The settings are: automatic logging (off), a channel resolver, a standard default logger, one spell id registry for
  the process (on) and a home. A wrong type raises `TypeError`, a relative home `ValueError`, a change after freezing
  `RuntimeError` (*recovered*, read). The builder hands out a frozen, unactivated object, and can't set the spell id
  setting.
- The first world settles the settings: with none installed it installs the defaults and freezes them, and installed
  ones are frozen, activated or not. `configure` only installs, and `activate` applies the logger switches, so after
  a later `configure` the old switches stay until `activate` runs again (*recovered*, read).
- `cleanup_aetheric_frames()` ends every world and keeps the Aether and its services (*recovered*, run).
- A refused birth of a world names who holds the place. The 30-second limit can't be set (*recovered*, read).
- A load takes the system for itself: other threads' new changes wait, and raise after their world's wait limit (at
  once, as `OverflowError`, when it's infinity); `cleanup_spell` and a change already waiting go on. A world that the
  load holds waits on the Mediator, and another is made at once. The load first waits at most 30 seconds for open
  changes, and gives up if they don't end. While a program holds the load gate, other threads' changes in running
  worlds wait (*recovered*, run).
- While a world is recorded, the record holds the settings as switches, never the objects or the home. Activating a
  spare settings object, never installed, overwrites them (*recovered*, run).
- A lookup by conduit id searches the live scopes one inside another, so its cost grows with them, and for a child
  nested some 2,000 deep it raises `RecursionError` (*recovered*, run).
- After Nexus is ended on its own, the next new Spellbook raises and says what to call (#504). After
  MutationResearch it raises that it was cleaned; after the Crystallizer a Spellbook is still made, and its bind
  raises (*recovered*, run).
- The Aether's end has no time limit of its own: each root gives its melds one second (D21), and disposal runs on the
  calling thread as long as it takes (*recovered*, read).

## Details: AethericFrame Services

- A world's settings: automatic or dynamic; AI-native; open to rooms or not; one configuration shared by its Books or
  not; caching and the cache folder; switches for binding, linking, clusters, transfers, contract changes and
  mutation windows; one for changes after conjure; and the longest that a change waits. A call that a switch refuses
  raises `RuntimeError` (*recovered*, read).
- Binding off refuses `bind`, `scan` and parked binds from the first one on, and `cleanup_spell` (*recovered*, run).
- Linking off refuses `link()` and `sever_link()`. Clusters off refuses making, deleting, joining, leaving and
  refreshing a cluster. Transfer off refuses a transfer (*recovered*, read).
- Contract changes off refuses the program's own contract calls, block and unblock among them, not what clusters,
  loads, cleanups, severing and transfers make (*recovered*, read).
- Every change after conjure off refuses bind, link, sever, transfer, cluster changes and `cleanup_spell`. A notch,
  index moves, a new link policy, block calls, `validate_resolution()` and `upgrade_to_normal` still go through
  (*recovered*, run).
- Mutation windows off, the default, refuses only a window of the kind "mutation" that a program opens itself;
  nothing in Melder opens one (*recovered*, read).
- AI-native needs a dynamic world: the conjure raises `ValueError` and the settings stay open. A wait limit of
  infinity means no limit on a wait for a claim; while a load runs, a change under it raises `OverflowError` at once
  (*recovered*, run).
- The world's directory finds roots and named children by exact name or by id; a name is a non-empty string,
  compared as written. It doesn't see an unnamed child; `get_conduit_by_id` on the Aether does. A missing one raises
  `ValueError`; `find_conduit_id_by_name` gives `None` (*recovered*, run).
- A notch moves the address claim to the new version and never takes another's. A spell id belongs to one Book of
  its scope: claimed at bind, given back when the spell is cleaned up, its bind is refused or the Book ends, and moved
  by a transfer without a gap. A world's addresses end with it (*recovered*, read).

## Details: Logging and Initialization Helpers

- The resolver is called with `groups`, `system_groups`, `props`, `channels` and `registrant` (*recovered*, read).
- `attach_logger` takes a channel logger, a standard logger or `None`; the default logger on the Aether's settings is
  a standard one (*recovered*, read).
- An id gives back its time as milliseconds, seconds or a UTC time, and its random part, in either letter case. A
  value that isn't text raises `TypeError`, a malformed one `ValueError`; `is_ulid` never raises (*recovered*, read).
- Ids made after the computer's clock is set back sort before older ones (*recovered*, read).

## Details: Storage Folders

- On Windows a refused rename is tried again, for about 3 seconds for a checkpoint or a formation and 0.1 seconds
  for a saved build plan. Elsewhere it is tried once (*recovered*, read).
- `flush_checkpoint`, `save_formation`, `reload_newest_checkpoint`, `reload_formations_from_external` and a
  bootstrap start raise `StorageFolderError` when the disk refuses. A checkpoint that can't be written stays in
  memory, and nothing goes to the program's own store then (*recovered*, read).

## Details: Utilities

- The pools of child conduits and spell spaces keep up to 20 for good, and at most 256. After 30 minutes in which
  a pool never had to build a new one, its target falls, every 10 minutes, by a tenth of the level it last rose to.
  Managed pools have their own settings (*recovered*, read).
- Weak containers: reading a dead entry of the dictionary by its key, or going over its values or items, raises
  `DeadReferenceError`; `get` gives the default and the keys still list it. `prune()` removes it, and `auto_prune`,
  off by default, does so by itself. The one-slot weak reference raises `ReferenceError` (*recovered*, run).
- A weak dictionary's `pop` of an absent key raises `KeyError` also with `None` as the default; giving a key a value
  that can't be held weakly raises `TypeError`, and the old value is gone (*recovered*, run).
- `with` on a weak container holds its lock; after `freeze()` a change raises `TypeError`. A hook on a freed value
  runs on whatever thread Python frees the value on (*recovered*, read).
- A lock guard's time limit counts for each lock; when one can't be had, it gives back what it took and raises
  `TimeoutError` (*recovered*, run).
- `MeldExecutionError` is a failed meld of a class that takes something, and names the spell and, where known, the
  node, parameter and cause; a class that takes nothing raises its constructor's own error (M11).
  `UnresolvedInputError` and `ManagedSpellExhaustedError` are such errors. `HookExecutionError` isn't one: a hook
  that raises stops the later ones, and one that fails after a bind leaves the spell bound (*recovered*, run).
- `MeldExecutionError`, `InternalRegistrationError`, `SpellIdCollisionError`, `SpellbookValidationError`,
  `SpellSpaceScopeError` and `PhaseSchedulerError` with its two kinds are `RuntimeError`s; `DeadReferenceError` is a
  `ReferenceError`. Not promised: that an error survives copying or pickling (*recovered*, run).
- The class describer answers for a class with Melder's agent markers, its own from the built table and others from
  the docstring; an unmarked one raises `ValueError`. It lists what the class itself defines, read from source; a
  nested class can be answered with a top-level class of its name. Inside Melder only a room's viewer uses it, about
  itself (*recovered*, read).

## Evidence

Written at fe92047fd (0.2.8431); checked and edited at 0.2.8436 to 0.2.8438 (the last two changed only generated
files and the version). Paths are under `src/melder/` unless they start elsewhere. "Probe" means a small script of
this pass; "reader" means a run in the coverage files in `coverage/`.

**Signed marks checked.** Lines with a D number against `decisions/INDEX.md`. #492 sections 1 and "Sign-off"; #496
section 3 "What must stay true" and its addition, approved with the plan (it leaves never-conjured Books out, so that
line is marked recovered); #504 section 3, the owner's decision of 2026-12-28; #488 and D66 (the signed section of
`src_architecture_design.md`); #403, whose line is quoted from the signed ConduitWard entry; #360 decision note of
2026-12-09; #209 note of 2026-12-19. The story `2026-07-19_melder_init_composition_story` records no owner sentence
about what is on the root, and the rulings of 2026-08-02 and 2026-08-04 took held objects off it
(`tests/unit/melder/test_package_public_surface.py` 234-289), so the two root lines are marked recovered.

**Public API.** `__init__.py` 54-176, 178, 181-211, 215-289. `pyproject.toml` 10, 72. Reader: import on 3.13 fails
with `NameError`; a warning on a normal build; no `from melder import` in the package. Cache at import:
`utilities/caching_system/asset_cache.py` 143-251; `utilities/storage/storage_folders.py` 174-223. Probe: an import
deleted an older cache folder and kept a newer one. Drain error: `nexus/nexus.py` 1847-1895,
`nexus/rift/rift_gate/rift_gate.py` 595. `StorageFolderError`: `crystallizer/asset_management/
asset_management_system.py` 268, 551, 659, 919; `crystallizer/crystal_loader_system/bootstrap_loader.py` 442.

**Documents.** `utilities/ai_native_support_tools/system_document_view.py` 353-389, 467-483, 545-946, 1056-1232;
`agent_text_reader.py` 107-113, 915-993; `__skills__.py` 25-77; `_build_assets/_system_documents/_builder.py`
374-480. Probe: failed-check view (section, cite and stream raise `KeyError`, get and search the reason); stream
ran past the end in 10 of 179 sections. Crafter: `protocol_crafter.py` 157-183, 482-559, 2633-2704, 1135-1216,
1557-1620. Probe: removal took the code and a decorator after it; `Tuple[int, '...']`; an enum default that doesn't
parse.

**Aether.** `aether/aether.py` 197-289 (start), 291-396 (end), 523-579, 619-764 (logger), 1103-1296 (configure,
activate, refusals), 1321-1413 and 1596-1713 (births), 1715-1817 (load calls), 1994-2030 and 2070-2217 (lookups),
2548-2643 (by id), 2842-2907 (seal). `aether/aether_configuration.py` 105-116, 722-868, 968-1055;
`aether_configuration_builder.py` 270-320. Probe: ended Aether (bind, conjure and cleanup of an old Book raise; three
calls raise `AttributeError`); services ended alone; `with md.Aether():` held a new Spellbook back, not
`find_frame`; lookup at depth 2,000 raised `RecursionError`. Reader: second cleanup returns early; world end beside
the Aether's; failing service and failed start; configure beside activate; load gate held after an interrupt.

**AethericFrame.** `aether/aetheric_frame/aetheric_frame.py` 173-250, 255-305 (end), 308-349 (order), 364-449,
780-908 (settings); `aetheric_frame_configuration.py` 111-129, 214-217, 892-965; `aether/spellbook/spellbook.py`
4425-4455, 10163-10351, 10499-10585; `aether/conduit/conduit.py` 1785-1876, 3770-3800, 7488-7510;
`conduit_cloud.py` 183-254, 385-406, 1000-1016, 1090-1102 (no world check). Deadlock:
`nexus/frame_descriptor_manager.py` 283-292, `nexus/nexus.py` 3325-3345; reader (hung 4 of 4). `nexus/
nexus_frame_manager.py` 446-483. Probe: never-conjured Book after its world ended, both id settings; settled world
refuses a re-set; not-a-number wait; disposal failure silent at a world's end, raised at a root's. Reader: switches,
names, addresses, another world's cluster member.

**Logging.** `aether/aether_utility_system.py` 158-184, 411-495; `utilities/logger/safe_logger.py` 107-172, 345-390;
`utilities/helpers/init_helpers.py` 85-145; `aether/spellbook/spellbook.py` 2191-2217; `aether/conduit/conduit.py`
1721-1745, 3114-3196; `utilities/helpers/ulid_factory.py` 81-284, 343-500. Probe: 56 members, 17 private; both levels
set to `INFO`; non-logger at a Book accepted; resolver `None` silent; raising handler left a root half ended; child
reused its first logger; a shared logger's `cleanup` counted 3 after a root, 4 after its world. Reader: the other
calls that raise after effect.

**Enums.** `utilities/helpers/general_helpers.py` 66-126, 255-293, 350-378; `nexus/rift/rift_space/devops_system/
rift_devops_system.py` 260-290; `crystallizer/crystals/recorded_unit_state.py`. Probe: capitals read; spaces,
`None` and another family refused; `StrEnum` equality. Reader: texts kept after the Aether's end.

**Storage Folders.** `utilities/storage/storage_folders.py` 76-283; `rename_when_free.py` 5-44;
`crystallizer/asset_management/crystallizer_cache.py` 87-88, 167-209; `utilities/caching_system/caching_system.py`
346-348, 1208-1240; `asset_cache.py` 214-251; `crystallizer/crystallizer.py` 844-855; `aether/aether.py` 1260-1296.
Probe: `use_home` moved the data folder with a live world; a configured home with a relative `MELDER_HOME` made the
first world.

**Utilities.** `utilities/general_base/cleanable.py` 140-196, 263-309, 395-440; `abstract_elastic_pool.py` 228-248,
328-378, 449-599; `aether/conduit/conduit.py` 377-395; `aether/conduit/creations/managed_spell_quantity.py` 215-281;
`utilities/synchronization/safeguard.py` 112-251, `fast_switch.py` 125-147; weak containers
(`utilities/data_structures/weak_data_structures/`); `utilities/custom_exceptions/` (bases);
`utilities/helpers/class_surface_ast_describer.py` 360-477, 697-800; `nexus/rift/frame_viewer/frame_viewer.py`
2380-2480; `utilities/custom_exceptions/unresolved_input_error.py` 444, 638;
`aether/spellbook/spell_compiler/codegen_creation_system/shared_assets/site_plan_lowering.py` 1971-1988. Users by
search. Probe: pool after its end; dead weak entry. Reader: pool end with a failing destroy and a return meanwhile;
weak list hooks; async helper.

**Build assets.** `_build_assets/_build_asset_runner.py` 268-361; `_bind_guard/_builder.py` 84-88, 205-251;
`_system_documents/_builder.py` 374-480; `.github/workflows/build-src-assets.yml` 31, `build-distributions.yml` 57.
Reader: hand edits that keep stamps pass; build-tool classes bind.

**Checked 2027-01-02.** The lines corrected or added that day rest on the evidence in `coverage/check_foundations.md`.
