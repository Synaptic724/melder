# Binding and Spellbook: draft for the whole design (#663)

**Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
already; lines marked *recovered* are not.

## For src_architecture_design.md

### Main parts

- **Binding Pipeline (Bind, Spell, SpellIndex)** makes a spell out of a class, a function or an object that exists
  already. It decides the spell's identity and address, keeps how it was bound, and holds which version of an index
  is active. It publishes nothing: that is Spellbook's. (signed, #441)
- **Spellbook Core (Binding and Conjure)** holds the spells of one part of a program: the active ones, the parked
  ones, and those that it borrows. It opens and closes the windows in which something is bound, and conjures its one
  root conduit. A Book ends with its root, and all its spells end with it. (signed, #440)
- **DI Descriptors and Contract Sockets** are what a constructor writes in a default to name a provider (`SpellMap`),
  or to leave a socket that a linked conduit may fill (`SpellContract`). They state a wish, and do nothing.
  (*recovered*, read)
- **Spellbook Configuration and System State** holds one Book's settings and hooks. The kind of world, automatic or
  dynamic, and what it refuses are the world's settings, which a Book sets with `configure_aether_frame`.
  (*recovered*, read)
- **Spell Examination Profiles** writes down what it finds in a bound thing: a kind, a signature and annotations.
  The
  compiler, the saved record and the rooms read it. It refuses nothing of its own: the binder goes by the kind that
  it reports. (*recovered*, read)

### Who may use what

- A program registers through a Spellbook: `bind`, `bind_inactive`, `scan` and `ensure_bound`, or with a
  `SpellBinder`, which calls `bind`. A conduit's calls go to its Book (*recovered*, read). Binding Pipeline
  publishes nothing: that is Spellbook's (signed, #441).
- Only Melder changes a SpellIndex; people change versions through a conduit (D55). Not built yet (#465).
- Spellbook Core may use Aether, AethericFrame, Binding Pipeline, SpellCompiler, Conduit, ConduitWard, Meld, DevOps
  Control Plane and Transaction Admission Plane. It tells Nexus, Crystallizer and MutationResearch. Aether only keeps
  the settings that a world shares, and calls nothing on a Book (signed, #440).
- Spellbook Core also uses ConduitCluster Auto-Sharing: a late bind lists a cluster spell in the clusters of the
  Book's root (signed, #619).
- Binding Pipeline also asks the Aether which package a module comes from, and borrows ConduitWard's permission and
  lending-rule types (*recovered*, read; #486).
- The user writes the descriptors; SpellCompiler, Meld and ConduitWard read them. They call nothing
  (*recovered*, read).
- The user writes a Book's settings until they're final. Spellbook Core, SpellCompiler, Conduit, Meld,
  PhaseScheduler and Crystallizer read them. In a recorded dynamic world, the settings hand their record to the
  Crystallizer when they're made final (*recovered*, read).
- Binding Pipeline makes the profiles; SpellCompiler, Nexus and Crystallizer read them (*recovered*, read).
- Melder's own classes can't be bound; a user's class that is built on one of them can (signed, #441).
- What isn't listed is forbidden.

### What holds everywhere

- A spell's id is the code of what is bound (D6), and one object registers once: in the process, or in each world
  (D7).
- One address has one active spell in its world (signed, #440). The address is the spellframe, or else the class
  name, plus the binding name (D84). The address of a function uses its own name, and so does that of an object
  with a `__name__` of its own. Upper and lower case don't count (*recovered*, run).
- Every version of an index is bound the way its first one was, and an index always has an active one (D10, D56).
  *Not kept today* by `remove_from_spell_index` (D56).
- The first conjure settles the kind of world (D3), also one that fails on its spells (*recovered*, run). Conjure
  refuses a broken graph (D5). After it, nothing changes in an automatic world (D4). The code keeps that for each
  Spellbook, and whether D4 means the Book or the world is open (see "Open questions: the whole").
- In a dynamic world, a change that fails its check stays (D13, D14). *Not kept today* for some faults (see
  Spellbook Core, "Known differences").

### Open questions: binding_spellbook

The questions under "Binding Pipeline" and "Spellbook" that are in the document stay. These are new.

1. **Spellbook: should an aborted bind window still mark and tell what it leaves bound?** In a dynamic world
   `Speaker` waits for `Dep`. `Dep` is bound late, and an after bind hook raises, or the bind is made inside an
   `except` block. `Dep` stays bound, but `Speaker` still raises `UnresolvedInputError`, also after
   `validate_resolution()` (run). The ruling of 2026-12-20 that this is no defect (#209) counted on
   `validate_resolution()` to tell the waiting classes, and since #531 it checks marked classes (and, at its first
   run after conjure, those that others are built on). Lending is decided: D92 and D100 lend what a lender binds
   after conjure, so a borrower of all that doesn't get `Dep` is a bug (S8). *Proposed:* yes. Nothing is undone, so
   what was bound is marked and told as in a window that commits; only its check is left out.
2. **Spellbook: should a conjure that fails change nothing?** In a new world a program binds two providers for one
   parameter, and `conjure()` raises. The Book's settings are final and the world is automatic now: the Book can't
   drop the extra provider, and `conjure(dynamic=True)` there runs automatic (run). *Proposed:* seal the settings and
   settle the kind of world only when a conjure succeeds.
3. **Spellbook: who ends a Book that never conjured, when its world ends?** A program binds `Needs` into a second
   Book of the world "jobs", and never conjures that Book. The world ends: the conjured Book ends with its root, the
   other one lives on, and `Needs` can't be bound in a new world of that name (run, with ids counted for the
   process). *Proposed:* the end of a world ends its Books that never conjured, too (D57).
4. **Configuration: should a second Book be refused another Book's settings object, or borrow it?**
   `Spellbook(aetheric_frame="two", configuration=cfg)` twice, then `one.cleanup()`: the other's next bind raises
   "SpellbookConfiguration has already been cleaned" (run; S2). `create_new_preset_spellbook()` hands one object to
   two Books the same way. D64 already gives each thing one owner. *Proposed:* refuse the second Book when it's made,
   with an error that says why; the design doesn't promise the preset call.
5. **Binding Pipeline: may functions go unchecked under a Protocol, against the signed line that what is bound under
   one has all its public members?** A factory bound under `Greeter` returns 7, and the class that asks for a
   `Greeter` is given 7 (run). Data that a Protocol only annotates isn't checked either. *Proposed:* yes, and the
   signed line is changed to say it: a function under a Protocol is only grouped, and a class or object is checked
   for the members that the Protocol defines.
6. **Spellbook: may a bind hook hold up other threads' binds?** A hook that runs before a bind starts a thread that
   binds on the same Book, and waits for it: after 30 seconds that bind is refused (run). *Proposed:* keep one bind
   of a Book at a time, hooks included, and say that a hook must not wait for another thread's bind on its Book.
7. **Descriptors: what does a payload promise?** `SpellMap(Db, override={"url": "b"})` on a `unique` `Db` that was
   built before hands over that `Db` without a word (run). `SpellMap(Repo, override=["mine"])` fails with "multiple
   values for argument 'db'", while `meld(Repo, override=["mine"])` gives "mine" to `db` (run). *Proposed:* a
   payload counts only when the provider is built for that consumer, and the design and the guide say so; one given
   by position takes the place of what Melder would fill, as the meld's own does.
8. **Profiles: what may people count on from `detailed`?** `bind(..., profile="detailed")` keeps members, docstrings
   and source text on the spell, and reads every attribute of a class: a descriptor that raises fails the bind, which
   `general` doesn't (run). *Proposed:* the design promises the two names, that a profile changes neither the id nor
   how the spell is built, and that only `detailed` runs a class's descriptors at a bind.

## For src_components_design.md

### Component: Binding Pipeline (Bind, Spell, SpellIndex)

- **Signed off:** 2026-12-28, #441, at c4f2f3554: the entry as it stood then, and its checks. Lines added since
  carry their own mark. Built in Melder 0.2.8363, but for the known differences.
- **Job:** Makes a spell out of a class, a function or an object that exists already. It decides the spell's
  identity and address, keeps how it was bound, and holds which version of an index is active. It publishes nothing:
  that is Spellbook's.
- **What the id is for** (the owner, 2026-12-25): it's a fingerprint of what somebody registers. By it, Melder
  knows that this code is this code, doesn't register the same thing twice, and notices when a cached plan
  doesn't fit any more. It has to go deep enough to tell two things apart. With too little in it, a change isn't
  noticed. With too much, the cache is made anew all the time. In doubt, it's made anew.
- **Promises:**
  - A spell's id is the code of what is bound: the names of its module and of itself, and its compiled code, with
    the code of its base classes. For an object that exists already, it's the code of its class and its data at the
    moment of the bind (D6, *published*). How something is bound isn't part of it (D6). Neither are line numbers,
    the order of the methods, and the imports at the top of the file (*recovered*).
  - The same code and the same data give the same id, whoever asks, from however deep in the program, and in every
    process with the same version of Python. Different data gives a different id. Right at Python's recursion
    limit, an id still comes from the type and repr (accepted on #409). *Not kept today:* #462, for objects of
    Python's library and of installed packages, whose data isn't read (canvas 7), also inside one of the
    program's own, which counts by its type alone. And for a `dict` inside an object, whose order counts (canvas
    9; run by melder_design_eng on 2026-12-25, #441).
  - A package that is installed counts with its version (D6), and that is the version of exactly the package
    that the class comes from (the owner, 2026-12-25). *Not kept today* for a package that is installed while
    the program runs and shares its first name with one that was there: it counts from the next start (run by
    melder_1, #525). A module that is loaded again is looked up again (#526).
    - The same object registers once (D6). *Not kept today* when two objects get the same id: `ensure_bound` then
      gives back the first one's id, and binds nothing (#462).
  - Two different objects that exist already can both be bound, each under a name of its own, also when they look
    alike (the owner, 2026-12-25). *Not kept today:* #462. How they're told apart isn't decided: parked by the owner
    on 2026-12-28 (#462).
  - Working an id out reads each thing that hangs on the object once, and remembers it until that bind is done. So
    the time goes by the number of things, and not by the number of ways to reach them (the owner, 2026-12-25).
    What can't change, such as code, may be remembered over several binds, until the conjure. Then it's cleaned
    up, so that nothing stays behind (the owner, 2026-12-25). Data isn't remembered that long, because it can
    change in between. Built in Melder 0.2.8374.
  - What can't become a spell is refused at the bind, and nothing of it is left: a module, a Protocol as a provider,
    a class as a spellframe, an object or a function with another lifetime than `unique`, a lambda without a name, a
    class of Melder's own (*published*).
  - What is bound under a Protocol has all public members that the Protocol asks for, also those that it
    inherits from other Protocols (the owner, 2026-12-25). Every parent counts, also Python's own abstract
    classes that Python allows there; of those, only `io.Reader` and `io.Writer` declare names that are checked
    (#461).
  - An argument that `bind` doesn't know becomes metadata of the spell (*published*, the owner, 2026-07-19). So it
    can't tell a typing error in a name from metadata, and that stays so (canvas 1).
  - A class that is cleaned up and bound again another way keeps its id, and gets another binding hash. Everything
    that is built on it is checked again before it's built the next time. So a `unique` that takes something with a
    shorter life now is refused (the owner, 2026-12-25).
  - Hooks run before a bind, with the new spell, and after it. An error in one of the first two stops the bind.
    After an error in the last, the spell stays bound (*published*).
  - A scan binds what a module itself has marked, each thing once, and nothing that it has only imported
    (*published*). When something goes wrong in the middle, it raises, and what was bound stays. The user corrects
    it (D13).
  - `bind_inactive` refuses what `bind` refuses, before any hook runs (signed, #472). Neither takes a number, a text,
    bytes, a truth value or `None`, also of a class built on one, such as an `IntEnum` member (*recovered*, run).
  - Not promised: the same id across versions of Python or in an optimized run of it, and what writing to a spell's
    fields or lists does (*recovered*, run for the id). Further promises stand in "Details: Binding Pipeline".
- **What people see:** A second bind of the same thing is refused, and the error names what is bound already.
  Disposal methods that a bind names are called, whatever was bound (D54). *Not kept today* for an object that
  exists already and for a function: nobody calls them there, and nothing says so (#460, canvas 2).
- **Always holds:**
  - Every version of an index has the spellframe and the binding name of its first one (D10). The class, the
    lifetime and the settings can be others. Without a spellframe, the name of the class is the address, so a
    renamed class is a new spell then.
  - The id of an index never changes, whatever version is active (*recovered*).
  - An index always has an active version (D56). *Not kept today* by `remove_from_spell_index`. It moves the version
    out into an index of its own, which names it as its active version, while the Book has no active spell for that
    index.
  - Only Melder changes what an index holds and which version is active, because the addresses have to change with
    it (D55). People go through a conduit. *Not kept today:* three public methods of the index change it alone
    (#465).
  - Only a parked version can be moved to another index (*recovered*). No meld builds a parked version, so a move
    needs no pause (the owner, 2026-12-28, #410). On 2026-07-12, a pause was planned for moves and transfers, too,
    so that they work like a notch. It was never switched on.
- **Used by, and uses:** Used by Spellbook, and by everything that holds a spell. Uses Spellbook, SpellCompiler,
  which reads what a constructor asks for, Meld, Creations and DevOps Control Plane.
- **Threads** (D62, D63): any thread may bind, scan or ask for an id, at any moment. The binds of one Book are
  made one at a time. Hooks run outside that step, because a hook may bind something itself (the owner,
  2026-09-21 and 2026-09-22). Two threads that bind the same thing at once get one spell and one refusal, and
  the refused bind is rolled back (the owner, 2026-12-28). Within one Book, the second bind waits for the first.
  Binds of different Books don't wait for each other: a check on the spell's id and address refuses the second
  one. The owner doesn't think that they need to be made one at a time, and wants to go over it on a ticket
  (2026-12-28).
  That ticket is #501. A spell is one object for all threads (*recovered*, read).
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): each thing releases every
  reference that it holds, and ends what it owns. **Used:** its one owner calls it, at the moment in the table. A
  second cleanup does nothing, and nothing uses the thing afterward.

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | The binder of a Book, which makes a spell out of what is bound | The Spellbook | One for all. One bind of a Book runs at a time | First thing when the Book ends. It lets go of the Book, its examiner, its id service and its hooks |
  | The id service, and what it remembers | The binder | One caller at a time, under the binder's lock. The call that only asks for an id makes its own | With the binder. What it remembers about code is cleaned up at the end of the conjure, and after that at the end of each bind window |
  | A spell | The Spellbook (D12) | One for all. Its lock guards later settings and its cleanup | When it's cleaned up (D15), or when its Book ends. It lets go of the class or object, which it never disposes, and of its hooks, its settings and what was built for it |
  | The index of a spell | The Spellbook | One for all. It has its own lock. Which version is active is read without it | When its last version goes, or when its Book ends. It lets go of its list of versions. Its id and its address, which are plain text, stay |
  | A scan | The call that runs it | One thread. Each call makes its own | When the call returns. Its cleanup runs when the scan ends, also when it fails (#489) |
  | Which installed package a module comes from (#486) | The Aether | One for all; kept for one load of a module | With the Aether. Books only borrow it. Built in 0.2.8364 |

  What a refused bind had made, it releases itself, before the error reaches the caller (the owner, 2026-12-28).
  *Not kept today* when one of the first checks refuses: the version list that was just made is never cleaned up,
  and only Python frees it. Nothing of it stays in the Book (#441, read and not run). What the id work remembers for
  one bind ends with that bind (the owner, 2026-12-28, #409). A borrower of a spell only lets go of it: that is
  ConduitWard's.
  Since 0.2.8371 an index is made only after every check, so the version list of a refused bind is no longer left
  behind (signed, #500). The profile that a refused bind has made is still left to Python (S5; *recovered*, run).
- **How we'll know:** its checks in `tests_components_design.md`.
  The checks for the lines added since stand in "Details: Binding Pipeline".
- **Known differences:** #460 (D54), #462, #465, and #525 for packages that are installed while the
  program runs. Without a ticket yet: canvas 9, the data inside an object (canvas 7), and
  `remove_from_spell_index` (D56).
  `remove_from_spell_index` (D56) is K10 in `bug_report.md`; the ids below are rows of it.
  Also (*recovered*; most in "Details: Binding Pipeline"): an existing object of a list, dict, set or tuple class
  counts by its items (D6; S11); a package's version can be another's (D6, D82; S20); functions and annotated data
  under a Protocol go unchecked; an object with a `__name__` of its own is addressed by it (D84); a scan refuses a
  marked object of another module's class (S27); an after bind hook that raises leaves the spell unchecked (D13; S7);
  lambdas are judged by what Melder looks at (S23); a module named like one of Python's counts as Python's (S17); a
  refused bind never ends its profile (D57; S5); a cleaned spell keeps its Protocol classes (D64), and reads of it
  raise `AttributeError` (S19); what fails in a spell's cleanup is reported to nobody; other parts write an index's
  lending rule and a spell's marks (D59); a name that Melder passes on itself is refused, not kept as metadata (S19);
  hooks given as a generator are dropped (S16); the spell's lock doesn't guard its later settings;
  `invalidate_spell()` beside melds makes melds fail (S14); a live spell that a room hands out does what the room's
  commands don't offer (F36).
  Against signed lines above (run): `bind_inactive` runs the before bind hook before it refuses a module, a registered
  object and others (#472; S29); a lambda that holds a function is accepted; a base from Python's library or an
  installed
  package counts by its name, not by its code, and an installed object by its printed form, not by its type alone; the
  Book's `bind_inactive` and `cleanup_spell` change versions without a conduit (D55), and a fourth method of the index
  has changed what it answers for since #408; the Aether, ConduitWard's types and the profiles are used too.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Nothing else is fixed for this part.
- **Details:** what each call does to a version and to its index is a table in the patch folder
  `441_binding_pipeline`, under "How it works" (not signed off).
  Further lines of this part stand in "Details: Binding Pipeline" at the end of this draft.
- **Why:** `decisions/INDEX.md`, D6, D7, D8, D10 and D54 to D56. The runs stand on #409 and #410.
- **Still open:** see `src_architecture_design.md`, "Open questions: Binding Pipeline".
- **Parked by the owner** on 2026-09-19 (#214): a switch, so that the names in a Book's configuration count for an
  object that exists already, too.

### Component: Spellbook Core (Binding and Conjure)

- **Signed off:** 2026-12-28, #440, at b2b26cfc0: binding, conjure and late binds, cleanup, and lookups and
  settings. That is the entry as it stood then; lines added since carry their own mark.
  Built in Melder 0.2.8363, but for the known differences.
- **Job:** Holds the spells of one part of a program: the active ones, the parked ones, and those that it borrows.
  It opens and closes the windows in which something is bound, and conjures its one root conduit. When a conduit
  asks for it, it carries out a notch, a move between indexes and a cleanup. What a spell is, the Binding Pipeline
  decides, and whether it's right, SpellCompiler finds out.
  It also decides whether a bind, a conjure or a cleanup may happen here, and which incident a late bind, a notch or
  a cleanup opens. Who may borrow a spell, ConduitWard decides (*recovered*, read).
- **Promises:**
  - `bind` registers one thing at one address with one lifetime, and gives back its id (*published*). The same
    object registers once (D6): once in the process by default, or once in each world when the Aether's
    configuration turns that off (`with_process_wide_unique_spell_ids(False)`), before the first world.
  - An address has one active spell in its world, and a second bind there is refused, and names it (the owner,
    2026-06-20).
  - `ensure_bound` binds what isn't registered yet, in one step, and says which of the two it was (*published*).
    *Not kept today* when two objects get the same id (#462). Telling look-alikes apart is meant to be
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
    owner, 2026-12-25). Whether it can end before that isn't settled (canvas 1).
  - A Book that never conjures has no root. Only the program ends it; the end of its world doesn't. Until then it
    holds its ids where they count for the whole process, and after its world has ended it binds nothing
    (*recovered*, run).
  - While a late bind is being checked, a meld of that spell on another thread is refused at once, and the caller
    tries again (D19).
  - Cleaning up a spell while another conduit borrows it takes back every loan. A borrow that starts meanwhile
    treats the version as gone (signed, #627).
  - Not promised: a walk over `spells` while another thread binds or cleans up, and a meld of a spell while
    `cleanup_spell` retires it, which can fail with an error that doesn't say why (*recovered*, run). Further
    promises stand in "Details: Spellbook Core".
- **What people see:** A call that isn't allowed here is refused with its reason, before anything has changed
  (*recovered*). *Not kept today* by `configure_aether_frame` (canvas 3). How a lookup that finds nothing
  answers isn't settled: today four of the seven give back nothing, and three raise (canvas 6). When a Book
  takes over the settings that its world shares, it says so, and leaves alone what somebody else holds. *Not
  kept today* (canvas 2).
- **Always holds:**
  - The id, the address, the index and the mark for "active" never say different things about a spell (D1). *Not
    kept today* when somebody calls an index directly (canvas of the Binding Pipeline, 12).
  - No meld builds or hands out a parked version (the owner, 2026-06-20). A purge, and the calls that look for live
    objects by id, reach it on purpose.
  - An id belongs to one Book, from its bind until that Book gives it up (D7).
  - The settings of a Book are final from its conjure on (*published*). *Not kept today* for the Book's own bind
    hooks, which can still be added then (run, #440).
    - Each window checks exactly what it has bound itself (*recovered*).
  - A cache that can't be read or written stops nothing (the owner, 2026-10-24).
- **Used by, and uses:** Used by AethericFrame, Conduit, ConduitWard, Meld, Binding Pipeline, SpellCompiler, DevOps
  Control Plane, Crystallizer and Nexus. Uses Aether, AethericFrame, Binding Pipeline, SpellCompiler, Conduit,
  ConduitWard, Meld, DevOps Control Plane and Transaction Admission Plane. It tells Nexus, Crystallizer and
  MutationResearch. It writes into Meld, Conduit, ConduitWard and its spells ("Where the borders leak" in `hld.md`).
  Aether only keeps the settings that a world shares, and calls nothing on a Book.
  It also uses ConduitCluster Auto-Sharing, to list a late bind in its root's clusters (signed, #619).
- **Threads** (D62, D63): any thread may use a Book, and it changes its own lists under its lock. A bind window
  belongs to the thread that opened it.
  One object for all threads. Binds, the conjure and checks of one Book take turns at the world's admission, and
  `cleanup_spell` doesn't (D23). Lookups by `spell_id` take no lock. Not promised: a call that races the Book's own
  end (*recovered*, read).
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): to release every reference
  that it holds, and to end what it owns. **Used:** the end of its root ends the Book. A second cleanup does
  nothing. It holds its spells and their indexes, its windows, its plans, and its one root conduit. When the
  Book ends, its root ends first, then its spells and their indexes, and its own fields last. The settings that
  its world shares, it only lets go of.

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | The Book | Its root conduit, which ends it when the root ends | One for all, with its own lock | When its root ends: everything below, and its logger last |
  | Its spells and their indexes, the parked versions too | The Book | See Binding Pipeline | Each spell, then its index, after the binder and the workers have ended |
  | What it has borrowed from other Books | The lender | One for all, under the Book's lock | The Book only clears its record |
  | Its open bind windows | The Book | One thread each: the one that opened it | When the window's session ends, or with the Book |
  | The worker threads that check and build | The Book | One pool for the Book | Before the spells. Each worker is told to stop, and waited for, up to 5 seconds. By reading, one that is still busy then goes on |
  | Its settings | The Book, unless its world shares one set | One for all | Ended with the Book. Shared ones are only let go of |
  | Its cache of plans | The Book | One for all | Ended with the Book |

  Since 0.2.8417 the worker threads live for one conjure only, so a conjured Book holds none, and a check after
  conjure runs on the caller's thread (signed, #622). When the Book ends, its ids and addresses are free again, and a
  recorded world drops the Book from its record (*recovered*, read).
- **How we'll know:** its checks in `tests_components_design.md`.
  The checks for the lines added since stand in "Details: Spellbook Core".
- **Known differences:** #294. Without a ticket yet: canvas 2, 3, 4, 7, 9 and 11, the Book's own bind
  hooks after conjure, and conjure hooks that run while the Book is locked. What a bind tells the others, and
  what happens when one of them fails, is open (#398).
  Canvas 3 is S3 in `bug_report.md`, and the ids below are rows of it.
  Also (D64): a Book ends a logger that the program handed to it and that has a `cleanup()`, though it only borrows
  it (run; S1). And two Books that are handed one configuration both own it: the end of either ends it, and the other
  one then fails at its next bind (run; S2).
  Also (*recovered*; each in "Details: Spellbook Core"): an aborted window tells and lends nothing of what it bound
  (S7, S8), and #209's ruling counted on a repair that #531 ended; a fault that only the plan step finds doesn't make
  a late bind raise (D13; B22); a conjure that fails, or is refused for its policy or root name, has sealed the
  settings and settled the world, so an automatic one can't drop the spell at fault (S9); a spell that can't be wired
  to its root is only logged (S10); the end of the Aether ends a shared configuration with its Books (D64; S21); a
  bind adds to some of the Book's lists without its lock, and `contracted_spells` can raise while links change (D62;
  S22); two Books that settle one world at once can come to disagree (D3); other parts read the Book's lists directly
  (D59); a meld beside a late bind can be refused as broken (B2); a notch or a link inside the Book's own bind window
  times out (B11); a window opened inside another checks nothing of its own (S30); checks take no turns where
  transactions
  are off after conjure (B4).
  Against signed lines above (run): the uses lists lack PhaseScheduler and Spellbook Configuration; a start with saved
  results checks no spell again, and a fault of the plan step raises `PhaseExecutionError`, not the report (B36);
  `remove_from_spell_index` leaves the version's index and the Book disagreeing (K10).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Nothing else is fixed for this part.
- **Details:** None.
  Further lines of this part stand in "Details: Spellbook Core" at the end of this draft.
- **Why:** `decisions/INDEX.md`, D1, D3 to D7, D13 to D15, D33, D36 and D56. The other decisions stand with
  their day in the patch folder `440_spellbook`, under "How it works".
- **Still open:** see `src_architecture_design.md`, "Open questions: Spellbook".

### Component: DI Descriptors and Contract Sockets

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** Lets a constructor say in a default what it wants, when the annotation isn't enough. `SpellMap` names a
  provider in this world. `SpellContract` leaves a socket that a linked conduit may fill. A descriptor only states
  the wish: it resolves, links and builds nothing (*recovered*, read).
- **Promises:**
  - `SpellMap(MyRepo)` takes `MyRepo` bound with no spellframe, under the default binding name, or under
    `binding_name` (*recovered*, read). What is bound under a spellframe is reached through the frame, never by its
    class (D8).
  - When the class that a `SpellMap` names is bound only at another address, conjure refuses it and names that
    address (D8).
  - Several candidates for one place are an error. A `SpellMap` with nothing at its address waits as a missing input
    (D9): the meld supplies the value, or raises and names what is missing (*recovered*, run).
  - A `SpellContract` without a provider is a missing input like any other: the `override` of a meld can hand the
    value over. Otherwise the meld raises before anything is built, and names the class, the parameter and the
    contract (D83). A borrower holds the provider that it's built with (D99).
  - Only a spell that the Book has borrowed fills a `SpellContract`; the Book's own spell at that address never does
    (*recovered*, run).
  - A `SpellContract` takes its provider by name, a class and a Protocol alike (the owner, 2026-12-30, #577).
  - A `SpellContract` works in a dynamic world only. An automatic world refuses it at conjure (*recovered*, run).
  - A descriptor's `override` reaches the provider's constructor as the very objects that were given, and a saved
    plan keeps a reference to them, never the values (*recovered*, read).
  - The meld's own `override` wins over it. A value given by name wins over the dependency. One given by position is
    added beside it, and the meld fails when both reach one parameter (*recovered*, run).
  - The payload counts only when the provider is built for this consumer: a shared provider that exists already is
    handed over as it is, without a word (*recovered*, run). Within one build, every place of a provider that is
    built once gets the object built with the payload, and two different payloads for it are refused when the plan is
    made (*recovered*, read).
  - A payload is read when the consumer's plan first runs. A later change of it reaches no object that the same plan
    builds (*recovered*, run).
  - A binding name is kept as written, and compared without regard to case (*recovered*, read). A descriptor is
    never bound as a spell (*recovered*, run).
- **What people see:** `ValueError` when neither `spell` nor a spellframe is given, and `TypeError` for a binding
  name that isn't a text (*recovered*, run). The kind of a payload isn't checked when it's made. One that isn't a
  dict, a list or a tuple, or two different ones for a shared provider, fail when the plan is made: conjure raises
  `PhaseExecutionError`, and bound late, the bind returns and the first meld raises it. A `SpellContract`'s
  payload is judged once a provider fills it (*recovered*, run).
- **Always holds:** the program owns a descriptor and may change it; Melder reads it and never changes it, except
  that the descriptor's own `cleanup()` empties its payload (*recovered*, read).
- **Used by, and uses:** Written by the user. Read by SpellCompiler, Meld and ConduitWard. It uses Melder's rule for
  addresses, and nothing else. It calls nothing and registers nothing (*recovered*, read).
- **Threads:** one object for all threads, without a lock: made once, and only read afterward (*recovered*, read).
- **Cleanup:** the descriptor lives as long as the default that declares it, and Melder never ends one. It only
  borrows the class, the spellframe and the payload. A `cleanup()` lets go of them and can run twice; it also empties
  a list or dict that the caller handed over (*recovered*, run).
- **How we'll know:** the class lookup, by a bare and a framed binding; several candidates and none, by their errors;
  the contract without a provider, with and without `override`, and beside the Book's own provider; the automatic
  world, by its refusal; the payload, by identity and by which one wins, and after a change; a payload by position.
- **Known differences:** D64: its `cleanup()` empties a list or dict that the caller handed over, which it only
  borrows (S4; run). D13: a fault in a payload doesn't make a late bind raise (B22; see Spellbook Core). D83: parts
  that the same meld builds first are built before the refusal (M5; run), and with the specialization setting a
  `SpellContract` itself can be passed in as the value (M2; run).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D8, D9, D83 and D99; #577.

### Component: Spellbook Configuration and System State

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** Holds the settings and hooks of one Book, or of all Books of a world that shares them, and seals them at
  conjure or at `configure_aether_frame`. It decides whether a value is acceptable. It doesn't decide which settings a
  Book uses, which the Book does, nor the kind of world and what it refuses, which are the world's settings. About a
  spell it decides what the Book's disposal names and their order add to its disposal list, and, with the compiler
  switch, the form of its build (*recovered*, read).
- **Promises:**
  - Every Book has settings: those handed to it, those that its world shares, or fresh defaults. Settings made for
    another world are refused when the Book is made (*recovered*, read).
  - The settings are the disposal switch, the disposal names and their priority, the threads and the time limit of a
    conjure, and a compiler switch that only `set_property` sets (*recovered*, read).
  - The defaults: no disposal names, five threads, 60 seconds for a phase, and the Book's disposal names after those
    of a bind (*recovered*, read). Settings made without `with_defaults()` need the switch, the names, the threads
    and the time limit before a conjure; binds work without them (*recovered*, run).
  - The settings are final from the conjure on (signed, #440). Writing to them then raises (*recovered*, run).
  - The two disposal settings can be written only once, also before that, because a bind counts on them (signed,
    #440).
  - What counts for a whole world isn't in a Book's settings, but in the settings of the world (signed, #440).
  - The kind of world is automatic or dynamic. The first conjure settles it (D3), also one that fails on its spells
    (*recovered*, run).
  - In a dynamic world that is recorded, a Book's settings have to be final before its first bind (signed, #440). A
    conjure that is refused for this leaves the world as it was (*recovered*, read).
  - `configure_aether_frame` takes `system_state`, `disposal`, `disposal_method_names` and optional settings of the
    world. It applies the world's values one after the other, then writes the two disposal values into the Book's
    settings, which works only when those don't hold them yet, and leaves the Book's settings final. A value that is
    refused leaves those before it in place (*recovered*, run). A conjure that fails leaves them final too (run).
  - A Book takes the bind hooks of its settings once, when it's made. `add_bind_hooks` and `clear_bind_hooks` change
    only that Book (*recovered*, read).
  - Other hooks have fixed names; an unknown name or something that can't be called is refused. Hooks are kept for
    one Book's id, or as defaults for all, and a Book's list takes the place of the default list of the same name.
    A hook kept for an id that no Book has never runs (*recovered*, read).
  - In a world that shares one settings object, the first one handed to it counts, at a conjure or at
    `configure_aether_frame`. A Book made later takes it, and is refused when handed another. A Book made before
    takes it at its conjure or `configure_aether_frame`, and ends its own, also one that the program handed in
    (*recovered*, read).
- **What people see:** `RuntimeError` when the settings are final, ended or written once already; `KeyError` for an
  unknown name (*recovered*, read). `set_property` takes any value: a wrong type is refused when the settings are
  made final, and the time limit's range only by its own method, so a negative limit set by name fails the conjure
  with `PhaseTimeoutError` (*recovered*, run). `add_disposal_methods` works only while no names are set, so after
  `with_defaults()` it raises (*recovered*, run). The switch `disposal` is kept, and nothing reads it (*recovered*,
  read). After the end, calls raise; two of them raise Python's own error (*recovered*, run).
- **Always holds:** a final configuration never changes (signed, #440). Hooks are only borrowed: the settings never
  run or end them (*recovered*, read).
- **Used by, and uses:** Used by Spellbook Core, SpellCompiler, Conduit, Meld, PhaseScheduler and Crystallizer, which
  records values and the names of hooks, never their code. Uses Crystallizer: when made final in a recorded dynamic
  world, the settings send the Book's record themselves. The Book hands them to its world to share. What isn't listed
  is forbidden (*recovered*, read).
- **Threads:** one object for all threads, one for each Book or for a whole world. `set_property`,
  `clear_properties` and the hook calls take its lock; loading the defaults and validating don't. Once final, it's
  only read (*recovered*, read).
- **Cleanup:** a Book ends a configuration of its own, and only lets go of one that its world shares (signed, #440).
  Ending it clears values and hooks, releases the callbacks without ending them, and can run twice. A world ends the
  one that it shares when it ends (*recovered*, read). The kind of world is a plain value.
- **How we'll know:** the defaults of a new Book; a write after conjure and a second write of a disposal setting, by
  their errors; bind hooks of one Book against another; a shared configuration that outlives one of its Books; the
  disposal list changed after conjure.
- **Known differences:**
  - D64: two Books that are handed one settings object end it for each other (S2), and at the end of the Aether the
    Books end the one that their world shares (S21; see Spellbook Core; run).
  - Against #440 (run; S12): the list of disposal names is borrowed, so changing it after conjure changes the disposal
    of what is bound later; and `clear_properties()` empties the write-once settings, also after a bind has used them.
  - `configure_aether_frame` changes the world and then raises (S3; see Spellbook Core). With default settings, any
    disposal value that it's given raises that way (run).
  - D59: the settings read a private field of the Crystallizer, and the Book reads private fields of the settings
    (read). No row in `bug_report.md`.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D3; the patch folder `440_spellbook`, under "How it works".

### Component: Spell Examination Profiles

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** Looks at what is bound and writes down what it finds, for others: a kind (class, function or object), a
  signature, annotations, and what the spell made of it. The `detailed` profile adds members, docstrings and
  source text. It refuses nothing of its own: the binder goes by the kind it reports, and only a `detailed` profile
  can fail a bind (*recovered*, run).
- **Promises:**
  - Every spell has a profile, from its bind until it ends (*recovered*, read).
  - `bind(profile=...)` takes `general`, the default, or `detailed`. Another name is refused, and nothing is
    registered (*recovered*, run). A program can't add a kind of its own.
  - A profile changes neither the id nor how the spell is built (*recovered*, read).
  - A type that isn't there while the program runs, such as one imported only for the type checker, stops no bind:
    it's kept as its text, never as an address. Annotations that can't be read at all count as none (*recovered*,
    read).
  - A bind runs the `__repr__` of an existing object, and of the defaults of a constructor or function. A `detailed`
    one runs it on the attributes of an existing object too, and reads every attribute of a class, which runs its
    descriptors; one that raises fails the bind (*recovered*, run).
  - Not promised: that a signature's text is the same in every process, since a default or annotation metadata whose
    own text holds an address keeps it (*recovered*, run); what a profile holds, beyond its name.
- **What people see:** `spell.profile`; `ValueError` for an unknown name, which doesn't list the two names
  (*recovered*, run).
- **Always holds:** a profile holds the bound object until its spell ends (*recovered*, read).
- **Used by, and uses:** Made by Binding Pipeline. Read by SpellCompiler (what the constructor asks for), Nexus (which
  publishes what a profile holds) and Crystallizer (which of the two kinds it was). It uses Python's own inspection.
  What isn't listed is forbidden (*recovered*, read).
- **Threads:** one object for all threads. The binder makes it under its lock, and the binding thread completes it
  before the spell is published; afterward Melder only reads it (*recovered*, read).
- **Cleanup:** the binder owns the examiner and ends it; no builder is ended by that. A spell owns its profile and
  ends it with itself, the inner parts first (*recovered*, read). Not kept today for the profile of a bind that a
  check refuses, which only Python frees (D57; run).
- **How we'll know:** both names and an unknown one; a bind of a class with a checker-only type; a class with a
  descriptor that raises, under both names; a spell's end, which ends its profile.
- **Known differences:** a refused bind doesn't clean up the profile that it made, and the helpers that a `detailed`
  profile uses are never ended (D57; run and read; S5, S25). What a profile publishes to a room holds live objects of
  the program (F51), and through it a hidden spell (F37), an object's `repr` (F40), the program's classes (F41) and an
  object that a reader can clean (F42) are reached.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D6 and D57. The rest has no recorded reason.

## Details: Binding Pipeline (Bind, Spell, SpellIndex)

Finer lines of this part. Lines with a decision or a ticket are signed; the others need the owner's yes.

**The id**

- `ensure_bound` and `check_if_bound` go by the id that `bind` would give, worked out without binding (*recovered*,
  read).
- A base class from Python's library counts by its name, and one from an installed package by its name and version;
  only the program's own base classes count by their code (*recovered*, read).
- Not promised: the same id across versions of Python, or in an optimized run of Python, which drops `assert` lines
  and so compiles other code (*recovered*, run).
- An existing object of a class built on a list, dict, set, frozenset or tuple, and a plain enum member, counts by
  its type's name and its items, or the member's name and value. Its other attributes and its class's code don't
  count. So two with the same items can't both be bound, and `ensure_bound` gives back the first one's id (against
  D6; *recovered*, run).
- An object of an installed package inside one of the program's own counts by its type, version and printed form, not
  by its type alone. A printed form that differs from run to run gives another id (*recovered*, run).
- Code counts as installed when its module's file lies in Python's package folders. A module elsewhere, also an
  editable install, isn't installed code. Python's own library is told by its module names, so a module of the
  program named like one of them, such as `profile`, counts as Python's (*recovered*, run).
- A module that no package lists counts with the version of the package that has the import's name, else of the first
  package by name under it. So does a class of a package that can't be read, when another shares its first name
  (against D6 and D82; *recovered*, run).
- An installed package that can't be read stops no bind. A warning names it, and a class from it counts with an
  unknown version (D82).
- A bind loads no module that the program hasn't loaded (D80).
- A function cached with `functools.cache` or `lru_cache` is a spell of its own. What such a cache, a
  `partialmethod`, a `singledispatchmethod`, a `DynamicClassAttribute` or an `enum.property` keeps counts in the id
  (signed, #561).
- A set that another thread changes while it's read doesn't fail the bind (signed, #562).

**The address and what may be bound**

- A spell's address is its spellframe, or else the name of the class or function, plus its binding name. The module
  isn't part of it (D84). Upper and lower case don't count in an address: a class `Cache` with no spellframe, the
  spellframe "CACHE" and a Protocol named `cache` are one address (*recovered*, run).
- That name is the thing's own `__name__`, or its type's name when it has none. So an existing object with a
  `__name__` of its own is addressed by it, not by its class name, against D84 (*recovered*, run).
- A lambda needs a binding name. A function keeps its own name, also when `functools.cache` wraps it, so the cached
  function and the plain one share an address (*recovered*, run).
- A spell keeps the kind of its spellframe: none, a text or a Protocol. A text only groups; a Protocol groups and is
  a contract (D8).
- `bind(..., resolvable=False)` registers a definition that Melder never builds or hands out, and its meld raises. A
  Protocol can be bound only like this. Anything but a `bool` raises `TypeError` (*recovered*, run). A constructor
  that needs a definition and isn't given it gets Melder's error that names the class (D93).
- A class or an existing object under a Protocol has every public member that the Protocol or a parent defines,
  callable where that one is. A function or a lambda under a Protocol is only grouped, and data that the Protocol
  only annotates isn't checked. That goes against the signed line "has all public members" (*recovered*, run).
- Whether something counts as a lambda goes by the callable that Melder looks at. A named function that holds a
  lambda from the code around it is refused as a lambda without a name, with an error that names an argument that
  `bind` doesn't take. An unnamed lambda that holds a function is accepted, and bound under `<lambda>`, against the
  signed refusal (*recovered*, run).

**What bind takes**

- A managed spell's settings are checked at the bind: a wrong one, or one given for another lifetime, is refused, and
  nothing is registered. They belong to how it's bound, not to its id (*recovered*, read).
- Disposal names count only for methods that the class has: a property, a classmethod and a missing name are dropped
  without a word. The Book's names come first or last by its priority setting, each once (*recovered*, run).
- An argument that `bind` doesn't know becomes `metadata`, with two exceptions: `pre_hooks`, `activation_hooks` and
  `post_hooks` are the spell's hooks, and a name that Melder passes on itself, such as `spell_name` or `spell_id`,
  fails with Python's `TypeError`. `scan_bind` refuses such a name when the mark is written (*recovered*, run; the
  scan read).
- The spell's hooks are copied at the bind. A value that can't be called is refused; a generator is taken as no
  hooks, without a word (*recovered*, read).
- A spell's own hooks run when a meld asks for that spell, not when it is built as a part of another (S15, perhaps
  meant; *recovered*, run).
- Bind hooks are the Book's, and a bind uses those registered when it started. Before hooks run ahead of the binder's
  checks, but not for `None`, numbers or texts, which the Book refuses first. Only ordinary errors of a hook become
  `HookExecutionError`; what a hook returns counts for nothing (*recovered*, read).
- A bind hook runs outside the binder's own lock, so it may bind something itself on its own thread. It runs inside
  the Book's bind window: a bind of the Book on another thread waits for it, and is refused after the transaction
  wait, 30 seconds by default (*recovered*, run).
- An error of an after bind hook leaves the spell bound, and aborts its window: in a conjured world the spell isn't
  checked then, and the classes that wait for it aren't told (against D13; *recovered*, run).

**Scans**

- A scan binds in the order in which the module defines things, and gives back the ids in that order. In a conjured
  world its binds share one window (*recovered*, read).
- A marked class or function that the module only imported makes the scan raise. So does a marked object whose class
  another module defines, also one that the scanned module made (*recovered*, run).
- A name added to the module while the scan runs makes it raise `RuntimeError`; what it has bound stays
  (*recovered*, run).

**What a spell says**

- How a spell is bound is its `binding_manifest`, with a hash of its own that is the same in every process: the
  address, the spellframe and its kind, the binding name as written, the lifetime, the disposal names in order,
  `resolvable` and the managed settings. Permission, hooks, metadata and the world aren't in it (*recovered*, read).
- `spell.validated` and `spell.is_broken` say what the last check found; both are `False` before any check
  (*recovered*, run).
- `spell.owner_conduit_info` names the root that owns the spell, `(None, None)` before conjure (*recovered*, run).
- The `spell_type` of an existing object bound with a binding name and no spellframe says only that the object
  exists already, not that it has a name (*recovered*, run).
- An index remembers the classes that it has served, also after a version is cleaned up (signed, #408).
- Not promised: writing to a spell's fields or lists; `timeout` and `retries` do nothing (*recovered*, read).

**What people see**

- A second registration of one object raises `SpellIdCollisionError`, which carries the id (*recovered*, run). With
  one registry for the process, the holder can be a Book of an ended world that never conjured. The message doesn't
  say so, and cleaning that Book up frees the id (*recovered*, run).
- A hook that fails stops with `HookExecutionError`, which carries the hook's own error (*recovered*, read).
- A spell that has ended still answers its id, address, spellframe, lifetime, permission and binding record, and
  keeps its Protocol classes until it's dropped (against D64). Its object, index, profile, metadata and check results
  raise Python's `AttributeError`, and so does printing a spell that was bound with no spellframe (*recovered*,
  run).
- An ended index keeps its id and binding, and lets go of its versions, the classes it answered for and its lending
  rule. Asking it for its active version raises Python's `AttributeError` (*recovered*, read).
- A spell's cleanup goes on when a part of it fails to end, and reports nothing (*recovered*, read).

**Known differences** (besides those above)

- Since #408, a fourth public method of the index changes what it answers for; #465 names three (*recovered*, read).
- The spell's lock guards its hooks, the mark of its owner and its cleanup; its other settings are written
  without it (*recovered*, read).
- Borders: ConduitWard, Spellbook Core and Crystallizer write an index's lending rule, and SpellCompiler writes a
  spell's marks and dependency list. The HLD's list of leaks names none of these (D59; *recovered*, read).
- SpellCompiler works out a spell's address and kind again from its parts, and the index the kind of a spellframe
  (D61; *recovered*, read).

**How we'll know** (for the lines added since): two addresses that differ only in case; a number and an `IntEnum`
member bound; a broken installed package; the loaded modules before and after a bind; two cached functions; a bind
beside a set that changes; a dict subclass bound twice; a scan of a marked object of an imported class; an after hook
that raises in a conjured world.

## Details: Spellbook Core (Binding and Conjure)

Finer lines of this part. Lines with a decision or a ticket are signed; the others need the owner's yes.

**Job**

- A Book belongs to one world, named when it's made (`default` if not), and makes that world if it isn't there
  (*recovered*, read).
- A `SpellBinder` only collects the choices of one bind and hands them to `bind`; of its own it decides only its
  starting choices (*recovered*, read).

**Registering**

- `bind_inactive` adds a version to an index of this Book without making it active, in a dynamic world only. Until a
  notch, no meld builds it, and it claims no address (*recovered*, run).
- `ensure_bound` on what is registered already makes no spell, runs no check and no hook, and its `block_index`
  blocks nothing (*recovered*, read).
- `registered_spell_id` and `check_if_bound` say whether `bind` would refuse an object as registered, and register
  nothing. Not promised: that the answer still holds a moment later (*recovered*, read).
- `bind` can block the new spell's whole index from lending, as it's bound (D91). `block_index=True` on
  `bind_inactive` does the same, its older versions too (*recovered*, read).
- A version that is bound as inactive through the Book reaches those who borrow its index, as one bound through a
  conduit does (signed, #572).
- In an automatic world, `bind_inactive` is refused, also before the conjure (*recovered*, read). Where the world's
  settings refuse binding, `bind`, `bind_inactive`, `scan` and `ensure_bound` are refused before anything changes
  (*recovered*, run).
- The conjured Book of an automatic world binds nothing more, while another Book of that world still binds and
  conjures (*recovered*, run; D4 leaves open which it means).

**The binder**

- A `SpellBinder` starts each registration with `unique`, `create` and `general` unless made with others, while
  `book.bind` has no default lifetime. Nothing is registered before `finalize()`, which gives back the id. A
  `finalize()` that raises keeps what was staged; after one that succeeds, it raises until `bind(x)` names the next
  thing. It offers `bind` only (*recovered*, run).
- It holds one registration, so one binder serves one thread. A hook list handed to its `bind` is added to in place,
  and a tuple there makes the hook calls raise (*recovered*, run). The program ends it; it holds the Book weakly, and
  what is staged until `finalize()`, `bind(x)` or `cleanup()` (*recovered*, run).

**Windows**

- A window is opened with `with book.transaction("bind"):`, or with `begin_transaction` and `end_transaction`
  (*recovered*, read).
- When a window commits in a conjured world, what it bound late is checked, the classes that wait for it are told,
  and it is lent to whoever borrows all from the Book's root. When one can't be given it, the call that ends the
  window raises, and the spells stay bound (*recovered*, read).
- A window aborts when an error leaves it, when a bind in it is refused, even if the caller catches the error (a
  target that can never be a spell doesn't count), and when a bind in it runs while an error is handled, as inside an
  `except` block (*recovered*, run). `end_transaction(..., success=False)` alone doesn't abort it (#209; read).
- An aborted window undoes nothing, checks nothing, tells no waiting class and lends nothing; the first meld of a
  spell it bound checks it (*recovered*, run).
- When MutationResearch can't record a bind, the bind stands, and the call raises (D78). Inside a window it raises at
  the window's end, naming each one (*recovered*, read).
- A notch or a link made inside a window waits for that window, and times out (B11; *recovered*, run).
- A window opened inside another on the same thread joins it: its binds are checked at the outer one's end
  (*recovered*, run).

**Conjure**

- A Book conjures once. It makes its settings final and settles the kind of world before it checks the spells, so a
  conjure that fails on its spells or its policy has done both. A root name that is taken is refused after the
  settings are final (*recovered*, run).
- A root is named `default` unless given a name, and a name is unique in a world: a second Book there has to name its
  root (*recovered*, run). A Book with nothing bound conjures an empty root (*recovered*, run).
- Conjure hooks in the Book's settings run before the root exists, when it's built, and after its spells are wired.
  An error in one is logged, and the conjure goes on (*recovered*, run).
- `conjure(validation_warnings=True)` logs once, grouped, what may fail later, to the Book's logger, or else one that
  the program registered with Melder; with neither, nothing shows (*recovered*, run).
- With the cache on, the default, conjure saves its checks and plans in Melder's cache folder, one file for each world
  and root name. A later start of an unchanged world takes them from there instead of checking again. A Book that
  holds a bound object or spellframe that overrides `__eq__`, such as a dataclass instance, checks every class again
  at each start, and so does a start that asks for the warning report (*recovered*, run).

**Notch, moves and retiring**

- A notch is refused before anything moves when the version isn't parked in that index, is being cleaned up, or
  another spell holds the index's address. One whose borrowers can't be updated, or whose check can't run, is undone,
  and the error comes out as it is (*recovered*, read).
- Only a parked version moves: with `add_to_spell_index` onto an index of this Book bound the same way, where an index
  left empty ends; or with `remove_from_spell_index` into one of its own, never the only version (*recovered*, read).
- `cleanup_spell` refuses a version that the Book doesn't own, one cleaned up already, and one that another call is
  cleaning up (*recovered*, read).
- A late bind also lists a cluster spell in the clusters of the Book's root (signed, #619).

**What people see**

- A bind at a taken address raises `RuntimeError`, which names the id that holds it (*recovered*, run).
- `find_spell_by_spell_id` sees the Book's own versions, active or parked. A lookup by index id or by address also
  sees the borrowed ones, and `get_spell_permissions` only the Book's own (*recovered*, read).
- A lookup by `spell_id` can give back nothing for a moment while a notch or a transfer of that spell is under way
  (*recovered*, read).
- `inspect_spell` looks in the world `default` unless told another, and makes that world if it's missing
  (*recovered*, run; #294).
- `spells` shows the active spells live; `contracted_spells` and `snapshot_state()` give copies (*recovered*, run).
- After the end, calls raise that the Book has been cleaned; `get_configuration`, `is_configuration_locked`,
  `get_spell_permissions` and `inspect_spell` raise Python's own error instead (*recovered*, run).
- A logger handed to a Book is set to level `INFO`. What is no logger is ignored without a word, and the Book then
  logs nothing (*recovered*, run).
- A bind that `disable_bind` refuses says "after conjure", also on a Book that hasn't conjured (*recovered*, run).

**Known differences** (each *recovered*; ids are rows of `bug_report.md`)

- An aborted window leaves what it bound unchecked. Classes that wait stay waiting, also after
  `validate_resolution()`, which since #531 checks marked classes and, at its first run after conjure, those that
  others are built on. Those who borrow all, or share in a cluster, don't get it: a borrower of all gets it only after
  `stop_borrowing_all` and borrowing all again. A refused bind or a bind inside `except` is enough. Against D92, D100
  and the ground of #209's ruling (S7, S8; run).
- A fault that only the plan step finds, such as a payload of the wrong kind, lets a late bind return without an
  error; its first meld raises `PhaseExecutionError`, and later melds an internal error (D13; B22; run).
- A conjure that fails has sealed the settings and settled the world. In an automatic world the Book then can't drop
  a spell, so "The Book can conjure again once the cause is gone" holds there only for a cause that isn't a spell,
  such as a taken root name (S9; run).
- A conjure refused for its policy or a taken root name has changed things before refusing, against "before anything
  has changed" (S9; run).
- A spell that can't be wired to its root, and an existing object that can't be stored, are only logged, and conjure
  returns, against "A conjure that fails anywhere ... raises" (S10; run with a stand-in for the fault).
- At the end of the Aether, the Books end the configuration that their world shares, the first while others still
  hold it (D64; S21; run).
- `contracted_spells` can raise while links change (D62; S22; run).
- Two Books that settle one world at once with different kinds: the one that asks for dynamic can fail (D3; run with
  an added delay).
- `bind` and `bind_inactive` add to the Book's owned ids and parked versions without its lock. Binds taking turns
  keeps two binds apart, not a reader that holds the lock, against "changes its own lists under its lock" (read).
- Other parts read the Book's lists directly, and the Book writes an index's lending rule (D59; read).
- Decided in two places: whether a world may bind, by the Book and by the Conduit; and whether a recorded world may
  conjure after early binds, at conjure and at an upgrade (D61; read).
- A meld beside a late bind of what it takes can be refused as broken (B2; run).
- A notch or a link inside a bind window of the Book times out (B11; run).

**How we'll know** (for the lines added since): threads counted before and after a conjure; a meld beside a late bind;
a cleanup beside a borrow; the refused calls of an automatic world; a blocked index that no link gets; a failed
conjure followed by a cleanup; a refusal caught inside a window; a bind in an `except` block beside a borrower of all.

## Evidence

Not for the design documents. Paths are under `src/melder/aether/` unless said otherwise. SB is
`spellbook/spellbook.py`, SCS `spellbook/spellbook_creation_system.py`, CONF
`spellbook/configuration/spellbook_configuration.py`, DIGEST `spellbook/bind/spell_code_digest.py`, EX
`spellbook/spell_compiler/spell_examiner/`. "E1-A" to "E1-H" are the cases of the editor's `probe_edit1.py`, "E2"
and "E3" are `probe_edit2.py` and `probe_edit3.py`, all in the session scratch folder `design/edit/binding_spellbook/`
(run on 0.2.8437; no source read here changed since 0.2.8436). "draft N" is probe N of the first draft's folder
`design/binding_spellbook/`. A name such as "spellbook_1 p3" is a reader's probe in `design/coverage/<slice>/`,
and "runs" are theirs.

The two signed entries are copied line for line from `src_components_design.md`; new lines are added between.

**Architecture lines**
- SpellBinder: `src/melder/__init__.py` exports it; `spellbook/spellbinder.py:925-969`.
- ConduitCluster: SB 7141-7155; #619 (plan and yes of 2026-12-31).
- Package and ward types: `spellbook/bind/bind.py:20`, `265`; `spellbook/bind/spell_index.py:8`.
- Settings to the record: CONF 396-482. Descriptor, settings and profile readers:
  `spellbook/spell_compiler/spell_requirements_finder/spell_requirements_finder.py:324-349`;
  `src/melder/nexus/frame_descriptor_manager.py:553-561`; `src/melder/crystallizer/crystals/spell_crystal.py:397-401`.
- Address names: `spellbook/bind/bind.py:819`; `src/melder/utilities/helpers/general_helpers.py:255-293`, `350-420`;
  spellbook_1 p1, spellbook_2 p14.
- Kind of world and failed conjure: SB 10756-10765; `spellbook_creation_system` order SCS 240-300; E3. Each Book: SB
  4433-4442; spellbook_3 p6.
- Open questions: 1: E1-A, E2, spellbook_3 p20; #209 comment 7893136054; #531 plan. 2: E1-G, E3. 3: draft 2,
  spellbook_3 p3, p4. 4: draft 5; SB 10356-10392. 5: spellbook_1 p20. 6: spellbook_1 p10, p11. 7: draft 7, E1-C.
  8: EX `inspectors/class_inspector.py:195-215`; checks_1 p11, p12.

**Binding Pipeline**
- Numbers refused: SB 9343-9380 (`bool`, numbers, text, bytes and their subclasses); `bind_inactive` SB 8292-8299.
- Refused bind: `spellbook/bind/bind.py:919-969`; #500. Profile not ended: `bind.py:810-915`; draft 6.
- Id by `bind`, `ensure_bound`, `check_if_bound`: `bind.py:1019-1087`; SB 2452-2564, 9206-9252.
- Base classes: DIGEST 407-443. Optimized run: DIGEST 642-706; spellbook_1 p3.
- Values: DIGEST 183-186, 362-371, 917-964; spellbook_1 p1, p2. Installed objects: DIGEST 1144-1189; spellbook_1 p2.
- Installed code and Python's names: DIGEST 1533-1617; spellbook_1 p17. Package version: `spellbook/bind/
  installed_packages.py:201-285`, `393-430`; spellbook_1 p3.
- D80, D82, #561, #562: `installed_packages.py:258-285`; DIGEST 917-964 and `_cached_text`, `_wrapper_text`; #561
  and #562 plans and yes.
- Addresses: `spellbook/spell.py:623-629`; `spellbook/bind/spell_index.py:219-268`; `bind.py:1620-1626`;
  spellbook_1 p13.
- Spellframe kind, definitions: `bind.py:776`, `791-796`, `1740-1789`; spellbook_2 p15, spellbook_3 p7.
- Protocol check: `bind.py:890-905`, `1791-1845`; spellbook_1 p1, p20.
- Lambdas: EX `inspectors/inspector_utility.py:132-172`, `strategies/binding_profile_strategy.py:205-245`; checks_2
  p23, p24.
- Managed and disposal: `bind.py:820-870`, `985-1016`, `1136-1233`; spellbook_1 p17.
- Metadata names: SB 8867-8873; `bind.py:924-964`; `spellbook/bind/scan.py:144-176`; spellbook_2 p1.
- Hooks: SB 9382-9429, 8807, 9031; `spell.py:1082-1128`; `bind.py:433-463`, `771-778`, `971-982`;
  `aetheric_frame/aetheric_frame_configuration.py:128` (30 s); spellbook_1 p10, p11.
- After hook: SB 9031 inside the window, 7076-7092; `aetheric_frame/dev_ops/change_control_manager/
  transaction_manager/transaction_mediator.py:837-838`; E2.
- Scans: `scan.py:870-888`; SB 9325-9341; spellbook_1 p2, p16; #441 row P12a.
- Manifest: `spellbook/bind/binding_manifest.py:150-174`, `292-318`; spellbook_1 p18.
- Spell's words: `spell.py:1679-1704`, `1848-1903`; `bind.py:1710-1718`; spellbook_2 p5, p17. Served classes:
  `spell_index.py:591-714`; #408 entry. Fields: `spell.py:532-533`.
- Errors: SB 9041-9079; `bind.py:457-463`; utilities_rest_2 p5; draft 1.
- Ended spell and index: `spell.py:764-832`; `spell_index.py:310-362`; spellbook_2 p1, p16; spellbook_1 p4, p14.
- Fourth method: `spell_index.py:591-632`. Lock: `spell.py:1117`, `1964`, `2018`, `2066`;
  `conduit/conduit_ward/conduit_ward.py:3505-3514`.
- Borders: `conduit_ward.py:3512-3514`; SB 6064, 8472; `src/melder/crystallizer/crystal_loader_system/
  graft_runner.py:520`, `545`; `restore_engine.py:2519`, `2542`; `spellbook/spell_compiler/phases/
  compiler_phase_3.py:1838`, `compiler_phase_5.py:217`. Twice: `spell_compiler/validation/strategies/
  duplicate_spell_name_strategy.py:98-126`; `spell_index.py:259-264`.

**Spellbook Core**
- Job: SB 330-333, 4420-4442, 5384-5400, 7240, 7455-7470.
- Unconjured Book: `aetheric_frame/aetheric_frame.py:255-292`, `364-389`; SB 426-455; draft 2; spellbook_3 p3, p4.
- Walk and meld beside a cleanup: SB 2282, 6403-6420, 7684-7714; `src/melder/utilities/synchronization/
  creation_gate.py:460-466`; spellbook_2 p8.
- Threads: SB 2444-2450; D23.
- Cleanup: SB 508-515, 540-548, 579-588, 604-614, 1001-1006; `src/melder/utilities/logger/safe_logger.py:143-180`;
  draft 3, draft 5; spellbook_3 p2. Shared configuration at the Aether's end: SB 9515-9557;
  `aether.py:335-354`; `aetheric_frame.py:289-292`; spellbook_3 p5.
- Aborted window: SB 6622-6750, 7016-7098; `transaction_mediator.py:837-838`, `981-983`;
  `conduit/conduit.py:8210-8244`; E1-A, E2, spellbook_3 p20 to p22.
- Plan fault: SCS 1827-1878; `conduit/meld/meld.py:1663-1699`, `2432-2437`; E1-H.
- Failed and refused conjure: SB 10756-10765; SCS 271-275, 955-971; spellbook_3 p1, p15; E1-G.
- Wiring only logged: SCS 1350-1514; spellbook_3 p6.
- Lists: SB 2302-2309, 8397-8428, 8933-8948, 10529-10542; `conduit_ward.py:926-927`; spellbook_3 p9, p10.
  Twice: SB 4420-4442, 10624-10650, 10888-10896; `conduit/conduit.py:1785-1804`.
- Registering: SB 6542-6550, 8292-8299, 8390-8430, 8470-8480, 8884-8886, 9206-9252; spellbook_3 p7, p11.
- Binder: `spellbook/spellbinder.py:88-196`, `293-367`, `925-969`; spellbook_2 p11.
- Windows: SB 6568-6580, 6753-6849, 7072-7155; spellbook_3 p14.
- Conjure: SB 10652-10774, 11012-11107; SCS 190-372, 1021-1090; `src/melder/utilities/caching_system/
  caching_system.py:386-408`; spellbook_3 p1, p6, p8, p15.
- Notch, moves, retiring: SB 4722-4755, 4895-4910, 5079-5100, 5690-5745, 6016-6054, 6095-6386.
- What people see: SB 978-1006, 2191-2217, 2374-2450, 2566-2612, 2701-2738, 2865-3048, 3051-3160; spellbook_3 p2,
  p17.

**DI Descriptors and Contract Sockets**
- `conduit/meld/contracts/spell_map.py:145-266`, `spell_contract.py:150-275`.
- Precedence: `spellbook/spell_compiler/codegen_creation_system/shared_assets/site_plan_lowering.py:337-358`; E1-C.
- Borrowed only: `spellbook/spell_compiler/artifact_processor/strategies/
  spell_occurrence_contract_processor_strategy.py:448-489`; E1-E. Automatic world: draft 4.
- Payload: `artifact_processor/strategies/spell_injection_processor_strategy.py:311-377`;
  `spellbook/spell_compiler/shared_assets/codegen_signature.py:169-216`; E1-D, E1-H, draft 7; plans_1 runs.
- Emptying and errors: draft 1.

**Spellbook Configuration and System State**
- Selection, defaults: SB 9433-9485; CONF 140-161, 640-675.
- Writes: CONF 271-327, 536-580, 1190-1215, 1420-1455; draft 1; spellbook_1 p4, p5.
- Final and record: CONF 329-482; SB 9807-9878. Hooks: CONF 780-810, 886-961, 1036-1103.
- World settings: SB 10163-10351; draft 1. Shared: SB 9877-9940; spellbook_3 p3. Cleanup: CONF 175-218.
- Private reads: CONF 452; SB 9464, 9838.

**Spell Examination Profiles**
- EX `spell_examiner.py:167-242`, `profiles/general_profile.py:141-188`, `profiles/detailed_profile.py:180-320`,
  `strategies/binding_profile_strategy.py:100-215`, `inspectors/class_inspector.py:195-215`.
- Signature text: `src/melder/utilities/helpers/signature_reflection.py:60-160`; E1-F; utilities_rest_2 p19.
- Descriptors and `__repr__`: checks_1 p11, p12; checks_2 p12, p38. Unknown name: draft 1.
- Refused bind: draft 6; `spellbook/spell.py:763-767` (the spell ends its profile). Helpers: `profiles/
  detailed_profile.py:188-201`, `302-316`.

**Changes after the break check** (`coverage/check_binding_spellbook.md` names the probes, in the session scratch
folder `design/break/`; paths under `src/melder/`)
- Settings readers: `utilities/synchronization/phase_scheduler.py:361-408`; searched `aether/conduit/conduit_ward/`.
- `configure_aether_frame`: `aether/spellbook/spellbook.py:10295-10351`; run `p_cfgdisp`.
- Later start: `aether/spellbook/spell_compiler/structural_snapshot/structural_snapshot.py:84-89`; run `p_later`.
- Warnings: runs `p_warn`, `p_reg`. Spell hooks: run `p_s15`. Nested window: run `p_signed2`.
- A notch in a window: run `p_b11`. The `disable_bind` text: run `p_disable`.
- Borrow all after an aborted window: run `p19b`. A recorded-world refusal: run `p_recorded`;
  `aether/spellbook/spellbook.py:10753-10761`. Conjure again in an automatic world: run `p_retry`.
- Ids per world: run `p_questions`. Nexus publishes profiles: `nexus/frame_descriptor_manager.py:553-558`.
