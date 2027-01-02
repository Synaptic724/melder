# Crystallizer: draft for the whole design (#663)

**Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
already; lines marked *recovered* are not.

## For src_architecture_design.md

### Main parts

- **Crystallizer Root, Persistence Record, And Module-World Surfaces** owns the record of a dynamic world's
  structure, its checkpoints and its saved pieces. It is there to save a world's shape, build it again in another
  run, and answer questions about what was recorded. It builds modules from saved text. The program ends them,
  and a load that fails ends the ones that it built (*recovered*, read).

### Who may use what

- **It may use** Aether, AethericFrame, the Aetheric Mediator, Spellbook, Binding Pipeline, SpellCompiler, Conduit,
  ConduitWard, ConduitCluster Auto-Sharing, Transaction Admission Plane, MutationResearch, Nexus and Storage Folders.
  A program's own store is reached only through the functions that the program gives it (*recovered*, read).
- **May use it:** every part that changes structure, to report what it did; MutationResearch, to read, and rooms
  through it; codegen rooms, to build modules from text; programs and agents, through its public calls
  (*recovered*, read).
- **Forbidden:** nobody else writes the record. Recording binds, notches and ends nothing in a world (*recovered*,
  read).
- A world is built again through the normal public calls, and only configurations are loaded directly (D29). Where a
  load goes further stands in the component's known differences.

### What holds everywhere

- While the Crystallizer is off, nothing is different: it only listens (D38). Only a dynamic world is recorded (D28).
- A saved record is code, and has to be kept as safe as code (signed, #660).
- A saved world belongs to the Python series that saved it (signed, #625).
- "A load never builds over something that is there" already stands under "Loading what was saved" (D73).

### Open questions: Crystallizer

The two questions that stand there today stay (a failed automatic checkpoint; a program of one file). New, the most
important first:

1. **When may a checkpoint be taken?** By D1, structure recorded wrong is a defect, and by D56 no index has only
   parked versions. Case, with automatic flush on: the first change an hour after the last automatic checkpoint is a
   notch of `Pricing`. The checkpoint holds both versions parked, and the next start says "complete" and has no
   `Pricing`. *Proposed:* take the automatic one when the change has ended, none during a load or the program's end,
   and let a manual one wait.
2. **How should a saved world with a broken spell load?** Case: a late bind closes a cycle, and the world goes on
   (D13). A load of its checkpoint is refused at conjure (D5), so the healthy classes don't come back either, against
   D30. *Proposed:* a load keeps such a spell bound and broken and names it, as the running world did. D5 stays for a
   program's own conjure.
3. **Which text does a version keep?** Case: version 1 of `Pricing` is bound; its file is edited, version 2 is
   notched in, and version 1 is blocked. Version 1's saved text is now version 2's, so bringing back version 1 gives
   version 2. *Proposed:* a version keeps the text of its first note, which can still differ from the code that runs
   when the file was edited before that note.
4. **Should recording that starts late be refused?** Case: bind `OrderBook`, switch recording on, save, and load in
   a new run: the load says "complete", and there is no `OrderBook`. D38's reason is that a recorded world must not
   start out wrong. *Proposed:* a clear error when recording is switched on while a dynamic Book has bound classes.
5. **One changed text refuses a whole load: change the code, or the signed line?** Case: someone adds a comment to a
   kept copy in a saved file, and the load refuses everything, while the signed line says that what doesn't match is
   left out and reported. *Proposed:* keep the refusal, so that nothing is half built, and change the line.
6. **Should a saved conduit carry its frame's settings and its cluster?** Case: a conduit with rooms on, in cluster
   `team`, loaded into a new program has neither. The report says that the frame's settings are missing, and nothing
   about the cluster. *Proposed:* carry both, and until then name the cluster too.
7. **Should a module without a file run at load only when something imports it, as a kept copy does?** Case: an
   agent's module imports `report_mail` inside a method. A load runs `report_mail` at once, while a kept copy of the
   program's own file would wait (#539). *Proposed:* the same rule for both.
8. **Should a shared store keep formations for each profile?** Case: two programs with two profiles share one SQLite
   file and both save "web"; the first one's formation is gone. *Proposed:* yes: keep them by kind, profile and name.

## For src_components_design.md

### Component: Crystallizer Root, Persistence Record, And Module-World Surfaces

- **Signed off:** 2026-12-31, the lines marked "signed": #616, #625, #539, #621, #628, and #660 and #661, filed
  after the owner's yes of that day to their plan. D lines by their decision. The rest is a draft (#682).
- **Job:** keeps dynamic worlds' structure as a record of plain data, answers questions about it, saves it and
  builds it again. It decides what a save holds, what the limit drops, which saved paths are opened and what is wrong
  with a save. It keeps no live object of a world and runs no meld; parts tell it what they did. A program's store is
  reached only through functions that the program connects (*recovered*, read).
- **Promises:** agent modules are modules made from text, without a file; kept copies are saved texts of the
  program's own files.
  - While recording is on, a dynamic conjure is refused when something was bound before the configuration was final
    (D38). One profile is active for the whole process; there is always one called "default", and a new one becomes
    the active one unless the caller says otherwise (D40).
  - Changes made to a world while recording is off aren't recorded. The Aether's settings are caught up when it is
    switched on (*recovered*, run).
  - What was recorded comes back as it was (D30). Melder leaves the user's own modules alone. It takes none into its
    care, and replaces none (D42).
  - Code that a room made keeps that room's limits when a saved world is loaded: what the room took away is taken
    away again (D103, not built).
  - Neither a bind nor the check before a load loads a module that the program hasn't loaded (D80). A saved class
    names each installed package that its modules import, with its version (D81).
  - Everything that Melder saves for a later load carries a manifest: the Python and Melder versions that made it,
    the record's format and the day. (signed, #625)
  - A record holds no Nexus token, only that one was set. After a load the program supplies it again, and until then
    the requirement refuses every call. (signed, #661)
  - Saved source runs only when it matches the hash recorded with it; what doesn't match is left out and reported.
    A saved record is code, and has to be kept as safe as code. (signed, #660)
  - A load or a graft of a save made under another Python series, such as 3.15 for a save from 3.14, is refused
    before anything is built, and the error names both. Any release of the same series loads. A save without a
    manifest loads as before, and the report says that it names no Python. (signed, #625)
  - Checking a saved record opens a file that the record names only under the program's `user_source_root_paths`, or
    the working directory when none is set. The roots are the running program's, never the record's. Any other
    path, a network share included, is reported and not opened, and counts as not checked. (signed, #616)
  - A restore or a graft doesn't contact a network share outside those roots, and doesn't run the record's saved
    copy of a module recorded there. The report says so, and names the setting that allows it. (signed, #616)
  - A load never builds over something that is there, and one that fails takes back all that it has built (D73).
  - A load that builds modules from kept source runs each one only when the program imports it. (signed, #539)
  - When a saved class lives in an agent module, the load runs it and the agent modules it needs (*recovered*, run).
  - Of several saved versions of one class from a file, a load builds one, from what the file holds now; the others
    are left out and named, and the rest loads (signed, #621).
  - An old version's code is brought back at runtime by putting its recorded source into a synthetic module and
    binding from it, so a load doesn't have to rebuild it (signed, #628).
  - *Not promised:* the order of binds, a graft that is all or nothing, or that "complete" means all (*recovered*, run).
- **What people see:**
  - A checkpoint stays in memory until it is flushed; only automatic ones can be written by themselves. A formation
    is written at once. An automatic checkpoint (every 60 minutes by default) needs a change (*recovered*, run).
  - A failed store or upload is counted, not logged; a failed fetch, list or delete raises. With strict uploads a
    store's error comes out of the call, and out of a late bind it leaves the bind half done (*recovered*, run; #301).
  - "complete" means that the steps ran. What a load tried to build and couldn't is listed as a shortfall; what a
    saved piece doesn't carry, such as a conduit's cluster, isn't (*recovered*, run).
- **Always holds:** one note for each recorded thing, of plain data; a newer one replaces it, and a removal recorded
  in the same profile takes it out. A checkpoint never changes once made (*recovered*, read).
- **Threads** (D62, D63): one object for all threads; the record and the folder each have their own lock, and the
  store's functions are called without one. Loads run one at a time, on four threads by default. Meanwhile another
  thread's late bind or new frame waits, and is refused after 30 seconds; melds go on. Outside a load it starts no
  thread (*recovered*, run).
- **Cleanup** (D57, D64): the Aether owns it and ends it after the worlds: loader, saving side, record with its
  checkpoints, settings, logger last. Saved files stay. A failed load takes back what it finished building, newest
  first. A module built from text stays until the program ends it with its `cleanup()` (*recovered*, run).
- **Used by, and uses:** as under "Who may use what" in the architecture design (*recovered*, read).
- **How we'll know:** a test for each signed line, and: conjure refused after early binds; nothing different while
  off; a load over a live name refused; a failed load leaves nothing (fails today, #520); each checkpoint loads alone
  (inside a notch: question 1); a left-out version named; a blocked old version still comes back (question 3).
- **Known differences** (each in full under "Details"):
  - D30, D70: not all that was recorded comes back (agent module order; #219, #556, #567, #630), a checkpoint can
    split a change, and a profile made late misses earlier binds.
  - #660, #628: one changed text refuses a whole load, and a saved text can be another version's.
  - #616: a network share spelled one way is opened (F6), and adopted recorder settings open a record's folders (F8).
  - D103: not built; after a load, a module that a room made runs with all of Python's built-ins (F5).
  - D73: a failed load can leave things behind (#520 among them), and other agent code can be used.
  - D42, D80, D81: a kept copy can hide a moved file; a bind can run a lazy module; editable installs aren't named.
  - D37, D62: a load past its time limit lets go early; loads and profile changes can fail beside other threads.
  - D1, D29, D59: a bind can end half done or lack its note, and private data is read and written across parts.
  - D57, D64: some things are never ended. Bugs are in #721; faults here are F3 to F9 and F13 (#731).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`
  (D59, D61, D63). Here: notes of plain data, replaced on change; a load keeps the way back of what it builds.
- **Details:** "Details" below; the canvases `crystallizer_recording.md` and `crystallizer_loading.md`, not signed.
- **Why:** #616, #625, #539, #621, #628, #660, #661; `decisions/INDEX.md`, D28, D29, D37, D38, D40, D69, D70, D73,
  D76, D77, D80, D81, D92, D100. Built in Melder 0.2.8410, 0.2.8413, 0.2.8420 and 0.2.8422.

## Details: Crystallizer Root, Persistence Record, And Module-World Surfaces

Finer behaviour, all *recovered* unless a D number or "signed" says otherwise.

### Recording

- Settings are closed once made final, and recording takes no new ones while it is on. Only the source folders must
  be set, and the defaults set them to the folder the program runs in. Other defaults: no source text kept; an
  automatic checkpoint not written to disk; 100 checkpoints; installed packages not followed (read).
- Before `activate` and after `deactivate`, the record, save, load and graft calls raise, and what parts report is
  ignored. Attaching and describing a store work without it (read). A removal made while recording is off, or while
  another profile is active, is missed, so a later load builds what was removed (run).
- For a class's note, Melder follows `import` lines from its module through your modules and agent modules, also
  inside functions and under `if TYPE_CHECKING:`. Installed packages are named and, unless set, not followed. A
  module is yours when it lies under a source folder and outside every Python environment (#327). A class in a file
  outside the source folders gets no hash and no saved text. A module loaded by name at run time may be missed (run).
- A loaded module is read once, and again only after a reload or a new import. Saved text is read from disk for each
  note. So a note may not describe the file as it is now, nor the saved text the code that runs (run).
- A problem met while reading (a syntax error, an import circle) stands only in the class's note: no check and no
  load report says it (run).
- With `remove_inactive_synthmodules` on, parking a version takes its agent module out, also when another agent
  module imports it later; that import runs the text again and makes new classes (run).
- An impact question answers from the active profile: which modules import this one, and which notes carry them.
  Asked nothing, it compares each noted hash with the file now (read).
- `get_spell_crystal` hands out the record's own note: read it at once, and don't keep it or clean it up. The
  research record's copy is shallow (run).
- What a load builds is recorded again, in the active profile, with its new ids (read).
- Settings, while they are made, and a start are for one thread. The caches that reading modules fills are one for
  all threads, each behind its own lock (read).
- A program that calls `cleanup()` on the Crystallizer can't bind late or make a Spellbook until the Aether is
  rebuilt (run).

### Saving

- Each checkpoint holds the whole world, and a load needs no other file (D70). A new version of Melder moves and
  converts no checkpoint and no formation (D69).
- Saves lie in a folder for each profile, in the data folder under Melder's home, which `MELDER_HOME` or the
  Aether's settings move (read).
- Programs that share a profile share its folder and its checkpoint limit, and laying them out is the user's job
  (D67).
- "default" can be cleared, not deleted; deleting the active profile makes "default" active. Deleting or clearing a
  profile keeps its checkpoints. A profile made or cleared while worlds run starts empty (read).
- `create_checkpoint` makes one also when nothing changed. In memory the limit counts all profiles together, and the
  one that came into memory first goes. On disk the oldest goes, by file name, and every `.json` or `.json.gz` file
  in the folder counts. A program's store is trimmed only by `apply_external_retention` (run).
- The automatic checkpoint is taken by the first change that comes 60 minutes (the default) after recording was
  switched on or after the last automatic one, of the active profile only (read).
- A reader of a saved file sees the old file or the new one, never half of one. A save under a formation's name
  replaces it, and formations have no limit (read).
- A conduit formation holds the conduit, the named conduits below it, the named and root ones above it, their Book
  with its indexes and versions, and the links and loans that touch them; no frame settings and no clusters. A frame
  formation holds the frame, its Books, conduits, links and clusters. Neither holds process settings, Nexus or
  research (read). An index graft holds every version of one index, from the active profile (read).
- `flush_checkpoint()` without an id writes what this run hasn't written or read, and sends what the store hasn't
  taken. A file that was deleted, or dropped by the limit, doesn't come back (read).
- A save holds module names and full file paths, the text of agent modules and, with source retention on, of the
  program's own: keep it as safe as the code (read).
- A record of format 5 or 6 is read, any other is refused with the reason. A newer minor format is read, and what it
  adds is ignored without a word (read).
- `reload_profile_from_cache` reads every file before it takes any: a damaged file stops it with nothing taken, and
  a file of a newer format stops it partway (run).
- A start restores only checkpoints made under its profile's name: a folder copied to another name is read, and the
  start comes up empty, without an error (run).

### The program's store

- The program gives functions to store, fetch, list and delete any kind (checkpoint, formation, index graft, live
  note), or to upload, download and list checkpoints only. Fetch and delete get a kind and an id, no profile. The
  functions run on the calling thread, maybe on several at once, with no time limit (read).
- With `upload_on_flush` on (the default), checkpoints and formations are sent after the folder write, formations
  only through the store function. With it on, an attach without a function that writes is refused. While a
  checkpoint is uploaded, other threads' changes wait (run).
- A failed checkpoint upload is tried again by the next flush without an id; a failed formation or live note isn't.
  Storing an index graft raises when the store didn't take it. `delete_formation(..., include_remote=True)` deletes
  the local copy first. A formation reload from the store takes only names that the folder doesn't have (run).
- The live copy sends notes of frames, Books, conduits, links, clusters, indexes, Nexus, research and process
  settings, but no versions, removals or switches, so a store can't rebuild the record from it (run).
- Ending the connection to a store lets go of the program's functions, and calls none of them (read).
- The ready-made SQLite store, imported only by a program that wants it, keeps one row for each kind and id and
  refuses to delete a row that isn't there. Attaching one configuration twice ends it while in use, and recording
  then fails (run).

### Checks

- A check of a checkpoint or formation and every load run the same eleven checks; a graft runs none. Blockers: a
  class whose Book isn't in the save; a module that can't be found and has no kept copy; an agent module saved
  without its text; a saved text that doesn't match its hash, used or not; nested scopes that don't fit; for a
  program of one file, another program's classes or ones it doesn't have (D76, D77); a research record that can't
  be read (read).
- Missing ends of links, loans and clusters, a missing frame note, a class that only the program can supply, changed
  or missing files, a path not opened, research that disagrees, and hooks and loggers to supply don't stop a load. A
  clean check doesn't promise a whole load (read).
- A class made inside a function is never found again in a program of one file, so its save never loads (#524) (run).
- `verify_checkpoint_chain` says "intact" when a load needs nothing else, not that it will build all that was there
  (run).

### Loading

- A load is refused before it builds anything: another Python series, a blocker, something that it brings already
  there, an unknown checkpoint (`KeyError`), or a record with one class in two frames that the live Aether, already
  set, allows only one spell id (read). A save without the Aether's settings (a named profile) isn't refused: it loads
  one of the two and gives a reason about file versions for the other (run).
- A load runs the same checks as `analyze_checkpoint` first, and a blocker stops it before it builds (run).
- It waits up to 30 seconds for changes that are open, also the caller's own, and is then refused. A second load on
  another thread waits for the first, without a limit. The program has to keep lesser scopes and SpellSpaces still
  while it loads (run).
- The report lists what was built and what was left out and why, the new ids of Books, conduits, indexes and links
  (not of clusters), the checks' findings and what was found alive (read).
- A spell's id is the code of the registered object, with its data and the version of an installed package (D6).
- So a class keeps its id across a load unless one of those changed, or Python runs with `-O` (read).
- A refused or failed load gives no report: the error says why, and a failed load names the step. A refused one lists
  what stopped it only as text; `analyze_checkpoint` gives the record's own blockers as data, not what the live program
  already holds (run).
- Ids that belong to one run are recorded, and never brought back (D29). A load never applies the saved settings of
  recording, and says that the save holds some (read).
- A load switches Nexus and MutationResearch on as the save left them, and gives an Aether that has no settings the
  saved ones. A failed load switches both off again; the Aether's settings stay (#517, read).
- A load keeps its claim as long as it runs. Finding a world that exists never waits for it; creating one on
  another thread waits at most 30 seconds, and is then refused (D37).
- A class from the file that a program was started from is built again when a program of that file name runs and
  the class is there. When it was deleted or renamed, nothing loads (D76, D77). A worker process counts as the
  program that started it (D76).
- A class whose module fails to import or no longer has it, and a link whose other end isn't in the save, are left
  out and named (run).
- Links, loans with their reasons, shares by hand and clusters come back, each cluster sharing as it did (D100), and
  borrow all is switched on again (D92). A block goes on after the loans, and a one-way link policy after the links.
  A cluster's leader isn't elected again, and the report says so (read).
- A saved mode that doesn't fit a live frame is reported, and the live one stays (D37). When a saved conduit goes
  into a live frame, the report also says that the frame was set up as dynamic, also when it stayed automatic (run).
- A saved conduit brings its Book with every version, and its named lesser scopes. It brings no frame settings, no
  cluster, and no link or loan, whose other end is another root. A new frame for it is dynamic, with rooms and
  AI-native use off (run).
- A saved piece can be loaded under another frame name; its file isn't changed. `skip_existing` builds a saved
  conduit without its name when the name is taken (read).
- A load builds parts that don't depend on each other side by side, on four threads by default, in rounds of at
  most 60 seconds. Past that it takes back and raises, and the slow part runs on (run).
- Kept copies are listed with Melder's import finder, which is put first in `sys.meta_path` once and never removed
  (run).
- A program ends an agent module with its `cleanup()`. After that, an object built from it fails when it reaches a
  public module name (run).
- A take-back passes over a part whose cleanup fails, without a word (read).

### Starting

- `CrystallizerBootstrap` switches recording on with the settings given, or the defaults, makes its profile the
  active one, reads the newest checkpoint from the folder or the store (all of them only for saves of older
  versions), and loads it. A profile without saves starts an empty world. For older saves in parts, it refuses a
  broken line of them, and loads one whose first parts are gone (read).
- It is used once, also when it fails. Started while recording is on, it is refused. A start that fails after it
  switched recording on leaves it on, so a new one is refused until `deactivate()` (run).

### Grafting

- A graft binds one saved index into a conjured Book: the selected version, then the others parked, as a new index;
  or each one whose binding matches into a given index. Of the versions of one class from a file, it takes one (read;
  #621).
- A version that the frame already has under its saved id refuses the graft before it binds, unless
  `skip_resident`. A bind refused partway raises; what was bound stays, and no report comes (run).
- A graft doesn't build agent modules: without the module loaded, its selected version refuses the graft, and a
  parked one is left out (run).

### An old version today

- It needs source retention, off by default, when that version was bound. Read its text from the saved checkpoint
  (`checkpoint_replay_data`), make a module from it in a codegen room (`materialize_codegen`), bind it with
  `bind_inactive` into the same index with the same binding name, and `notch_spell` to it. The room's rules must allow
  the text's imports, which the default rules don't. Its id is new, because the module's name is part of an id. The
  next save keeps it with its text (run).

### Errors a program meets

- An unknown profile, checkpoint or formation is a `KeyError`, which for profiles and checkpoints lists the known
  ones. A damaged checkpoint file is a `ValueError` that names it; a damaged formation file is Python's own JSON
  error, without the file. A refused write is a `StorageFolderError` that names the folder and `MELDER_HOME`. A
  `.json` file that isn't a checkpoint, left in a profile's folder, can stop a start with an error that doesn't
  name it (run).

### Known differences, in full

- D30: agent modules are built by package depth and then name, not by their imports. One that imports a later one
  isn't built, its class is left out and the load says "complete". The half-run module stays loaded, and a second
  load in the process takes it as it is (run).
- D30: a program file's class that imports an agent module isn't built in a new process, and an agent module doesn't
  get the kept copy of a missing program file (run).
- D30: a version parked alone (#219; D56 has since said that no index holds only parked versions), old ids in
  research histories (#556) and a cached function (#567) don't come back as saved.
- D30, D33: a SpellIndex borrowed by hand comes back as one version lent, so at the lender's next notch the
  borrower's meld raises (run).
- D30: a world with a broken spell (D13) can't be loaded at all, because conjure refuses it (D5) (run).
- D30: a profile chosen after the Aether got its settings lacks them. A world with ids for each frame, loaded by a
  program that sets none, can then come back a class short and say "complete" (run).
- D30: a module file with a byte order mark isn't parsed, so no imports or hash are noted, and its kept copy doesn't
  run (run).
- D70, D56: an automatic checkpoint can fall between two steps of a change, during a load or while the program ends.
  One taken inside a notch holds both versions parked, and a load of it says "complete" and builds neither. With
  automatic flush on, the next start loads it (run).
- D70: a profile made while worlds run holds only later changes, and a load refuses it when one of them is a bind
  (run; noted on #398).
- The hash line (#660): a checkpoint or formation load refuses the whole save over one changed text, also one that
  it would never use (run).
- The old-version line (#628): blocking, whitelisting or transferring a version reads its module's file again, so
  its saved text can be another version's (run; a transfer by reading).
- #630: a version that a load leaves out isn't in later saves, against the owner's decision of 2026-12-31 (run).
- D73: a failed load can leave the settings it gave the Aether (#520), a Nexus note in the record, an agent module
  that raised while it was built, and what a slow part builds after its round's limit. When the load runs on one
  thread and imported code raises `SystemExit`, everything that it built stays (run).
- D73: an agent module loaded with other code is refused only when a class from an agent module needs it. One that
  only a program file's class imports is used without a word (run).
- D42: a kept copy that a load lists also hides a file of that name elsewhere on the path, for the whole program
  (run).
- D80: with recording on, a bind runs a module that the program set to load on first use, and so can a check of a
  save (run; the check by reading).
- D81: a package installed from a folder outside the site folders (an editable install) isn't named (read).
- D37: past a round's limit the load lets go of its gate, and a few seconds later of its claim, while the slow part
  still runs (read).
- D62: in a parallel load, two Books that share an agent module can run it twice, or one meets it half-run and loses
  its class while the load says "complete" (run).
- D62: deleting a profile, or attaching another store, while other threads record makes their changes raise after
  they are made, and the record can miss them (run).
- D1: when reading a bound class's modules raises, the class stays bound and melds, with no note, and after a late
  bind it can't be found by its id (run). What the Crystallizer does when it can't hear of a change is open (D78).
- D29, D59: a load, a graft and the recorder read and write private fields of other parts and call their private
  methods (lending rules, served classes, a loan's cluster mark, frames, cluster joins), and codegen rooms read the
  register of agent modules. The high-level design's list of leaking borders has none of this (read).
- D59: the load works out some rules of ConduitWard and the clusters again, and the start judges older saves by a
  rule of its own. The settings hand out their own table of settings, and a change to it is accepted (run).
- A research record of the wrong shape makes a check raise `TypeError` instead of naming a blocker (run).
- D57, D64: nothing ends agent modules, the caches that reading modules fills, settings that a second `configure()`
  replaced, settings of a start that failed early, or a failed load's report (run; the report by reading).
- #616: a network share spelled one way is opened, so a load or a check contacts it (F6, #746). A program that adopts
  a record's recorder settings opens the record's folders (F8, #731).
- D103: not built. After a save and a load, a module that a room made runs with all of Python's built-ins (F5, #743).
- D1: with strict uploads, a store that fails during a late bind leaves the Book with the spell and its world without
  it, and Nexus and the post hooks are skipped (run). No ticket.
- Faults somebody could use that bear on this part: F3 to F9 and F13 of `bug_report.md` (#731). Its bugs are in #721.

## Evidence

Paths are below `src/melder/crystallizer/` unless said otherwise. Code read on 2027-01-02; runs on Windows, by this
epic's readers at 0.2.8433 and 0.2.8434, and for the draft's first lines at 0.2.8431.

- **Job, uses:** imports below `crystallizer/`; `crystal_loader_system/restore_engine.py` 3262, 3398, 3621, 3790
  (link transactions, cluster join); `nexus/rift/command_system/codegen_command_system.py` 969-988.
- **Signed lines:** the entry "Component: Crystallizer" in `src_components_design.md`, word for word; plans on #616,
  #625, #539, #621 and #628's outcome; #660 and #661 for the hash and token lines (owner's yes, 2026-12-31).
- **D38, D40:** `aether/spellbook/spellbook.py` 10587-10650; `persistence/persistence_system.py` 588-700.
- **Recording on and off:** `crystallizer.py` 581-616, 618-710, 1146-1175, 3273-3286; attach and describe 2726-2795.
- **Walk and notes:** `crystal_analysis/module_finder.py` 62-86; `crystal_analyzer.py` 1357-1409, 1429-1433,
  1503-1525, 1665-1694, 1965-1978; `user_source_custody_strategy.py` 240-282; `crystals/spell_crystal.py` 397-409;
  `persistence/persistence_profile.py` 794-863, 1022-1046. Runs: `probe_remade.py` (10, 10, 20), `probe_bom.py`,
  `probe_lazy_control.py`, `probe_analysis.py`, `p_handout.py`, `p_shallow.py`.
- **Parked modules:** `synthetic_module.py` 1620-1653; nothing calls `update_analysis`. Run `p12`.
- **Checkpoints and limits:** `crystallizer.py` 796-855, 2015-2061; `persistence_system.py` 898-1045;
  `asset_management/asset_management_system.py` 213-339; `crystallizer_cache.py` 211-377. Runs: `p_retention.py`,
  `p_midnotch.py`, `p_profiles.py`, `p_midchange.py`; `p09`, `p23`. Notch order: `spellbook.py` 1822-1897, 4908-4937.
- **Reading back and the store:** `persistence/record_version.py` 135-137, 224-276; `asset_management_system.py`
  429-608, 636-676, 757-801, 929-1147, 1253-1270; `external_persistence_manager.py` 127-155, 223-272, 417-443;
  `adapters/sqlite_mesh_adapter.py` 229-268, 309-350, 450-458. Runs: `p_partial.py`, `p_copied.py`, `p_emission.py`,
  `p_strict.py`, `p_slow_upload.py`, `p_reattach.py`, `p_formations_public.py`, `p_stray.py`.
- **Formations and grafts:** `persistence_profile.py` 905-975, 1263-1448; `graft_runner.py` 280-455, 461-549,
  746-811. Runs `p08`, `p16`.
- **Checks:** `crystal_analysis/preflight/persistence_analyzer.py` 129-219; `hydration_strategy.py` 116-178,
  205-223; the two source integrity strategies. Runs `p30`, `probe_retained.py`, `onefile_shop.py`.
- **Loading:** `crystal_loader_system/restore_engine.py` 856-1026, 1062-1225, 1658-1719, 1823-1842, 2148-2263,
  2410-2550, 2625-2646, 2684-2797, 2988-3075, 3246-3449, 3508-3651, 3828-3866, 3980-4030, 4105-4114;
  `load_admission.py` 178-195, 249-252, 411-440; `load_collisions.py` 98-121, 245-267; `crystal_loader_system.py`
  424-462, 520-561; `aether/aether.py` 1766-1793. Runs `p06`, `p07`, `p10`, `p14`, `p19`, `p25`, `p26`, `p29`.
- **Agent modules and kept copies:** `synthetic_module.py` 469-537, 923-950, 1056-1065, 1375-1387;
  `user_world_rebuild.py` 92-167. Runs `p01`, `p02`, `p11`, `p18`, `p21`, `p22`, `p24`, `p28`.
- **Failed load:** `restore_engine.py` 756-794, 1017-1024, 4105-4114. Runs `p01`, `p05`, `p13`, `p15`, `p20`.
- **Starting:** `crystal_loader_system/bootstrap_loader.py` 145-188, 422-498; `persistence_system.py` 1212-1366.
  Runs: `probe_bootstrap.py`, `probe_retry.py`, `probe_regime.py`.
- **Private reads and writes:** `restore_engine.py` 2287, 2513-2550, 2711-2713, 3263, 3398, 3508-3515, 3626-3651,
  3792; `graft_runner.py` 313, 337, 520-549; `codegen_command_system.py` 996-999, 1080-1081.
- **Cleanup and threads:** `crystallizer.py` 284-346; `aether/aether.py` 344-361; `restore_engine.py` 732-794;
  `synthetic_module.py` 1593-1618 (`clear_import_registry` has no caller). Runs `probe_methods.py`,
  `probe_caches.py`, `p_race3.py`, `p_race4.py`, `p17b`.
- **Old-version route:** run in three processes on 0.2.8431. Version 1 (answers 10) swapped to version 2 (20) and
  saved; the load left version 1 out; its text came from `checkpoint_replay_data`; a codegen room with the
  `permissive` profile made it; `bind_inactive` and `notch_spell` answered 10, and a third process loaded it.
- **#219, #556, #567, #520, #524, #630:** the tickets' bodies; not run again.
- **Added after the break check:** half bind: `aether/spellbook/spellbook.py` 9004-9031 (notes are sent before the
  frame hears of the spell), run `p_strict_crystal.py`. Store failures: `p_store_reads.py`. Named profile:
  `probe_regime.py`. Second load: `p01`, `p02`. Agent module with other code: `load_collisions.py`, run
  `p_dep_module_other_code.py`. Settings given by a load: `restore_engine.py` 1628-1719, 1844-2062, 4090-4115. Ids:
  `aether/spellbook/bind/spell_code_digest.py` 55-74. Finder: `synthetic_module.py` 1367-1395. Settings caught up:
  `crystallizer.py` (`activate`). Save folders: `asset_management/crystallizer_cache.py` 211-377. F5, F6, F8:
  `bug_report.md`.
