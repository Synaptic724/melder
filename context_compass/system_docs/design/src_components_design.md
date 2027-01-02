<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# src_components_design.md: one entry for each part

**Read this first: most of this document is a draft, and a draft is not the design** (D102). It covers every part of
`src/melder`, so that the owner can sign it off part by part. Only signed lines count: a line that its entry's
"Signed off" line covers, or a line that names a decision (D number), or is marked *signed* with its ticket, and is
not marked *recovered*. Everything else says what the code appears to do today, or what somebody proposes. Don't build
from it, check a plan against it, change code to match it, write a test that locks it in, or give it as the reason
for anything. Ask `melder_architect`; a promise goes to the owner.

How to read an entry:
- *recovered* means worked back from the code, by reading it or by running it. Nobody has said it was meant.
- "Known differences" and *Not kept today* say where the code breaks a line. Ids such as B2 or K13 are rows of the
  bug report, `system_docs/patches/active/663_whole_design/bug_report.md`.
- "Details" names where the longer text is. The evidence for the lines stands in the same draft, under "Evidence".
- The questions that are still open stand at the end of `src_architecture_design.md`.
- Each part's draft lies in `system_docs/patches/active/663_whole_design/`.

## C3 Components Catalog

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
  Further lines of this part stand in `663_whole_design/binding_spellbook.md`, "Details: Binding Pipeline".
- **Why:** `decisions/INDEX.md`, D6, D7, D8, D10 and D54 to D56. The runs stand on #409 and #410.
- **Still open:** see `src_architecture_design.md`, "Open questions: Binding Pipeline".
- **Parked by the owner** on 2026-09-19 (#214): a switch, so that the names in a Book's configuration count for an
  object that exists already, too.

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
  Further lines of this part stand in `663_whole_design/binding_spellbook.md`, "Details: Spellbook Core".
- **Why:** `decisions/INDEX.md`, D1, D3 to D7, D13 to D15, D33, D36 and D56. The other decisions stand with
  their day in the patch folder `440_spellbook`, under "How it works".
- **Still open:** see `src_architecture_design.md`, "Open questions: Spellbook".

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
- **Details:** `663_whole_design/spellcompiler.md`, under "Details", and the ten signed class cases in
  `466_sort_the_design_docs/constructor_parameters.md`.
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

### Component: Meld Resolution Runtime

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job** (*recovered*, read): the way from a registered spell to a live object. It decides which spell a request names,
  whether it may run now and which store a look or a purge reads, then finds the object or hands the building to the
  spell's plan. It registers nothing, keeps no objects (Creations) and doesn't decide how one is built (SpellCompiler).
- **Promises:**
  - By index id, a meld gets the version that the index has active; by name, class or address, the one active at that
    address (*recovered*, run). A `spell_id` is exactly one version, and an inactive one is never built (D88).
  - A class gets that class or a version of it (D53). What is bound under a spellframe or a binding name is reached that
    way, never by its class (D8). Several candidates are refused (D9), also a second one that sharing brought (D96).
  - A meld that needs what nobody provides is refused, and the error names it (D83, D93; a typed input: run, D9);
    `override` can hand it over. A `SpellContract` that nothing fills: a meld that needs it raises before anything is
    built, and names the class, the parameter and the contract (D83).
  - A recheck is lazy: a change marks the spell, and the next meld reads the mark (D35). It checks the parts, then the
    spell, before anything is built (*recovered*, read). Another thread's bind of it refuses the meld at once (D19).
  - A borrower of an index gets the owner's new version after a notch, checked at its own meld (D33). A borrowed spell
    is built only with parts that the borrower holds, unless the object is there or the part is passed (D99; only by
    name, *recovered*, run).
  - A kept object is built once, however many threads ask; its `many` parts may be built by each (*recovered*, run).
  - `override` gives constructor arguments, by name also for something inside. Once it exists, the melded object refuses
    every `override`, and a shared object inside refuses values for its own parameters. A managed spell builds a new
    object instead (*recovered*, run; D75).
  - Hooks run only for the spell melded itself. A managed spell's activation hooks run at every lend (signed,
    2026-10-16, epic `managed_spell_quantity`; the rest *recovered*, run). Only a conduit has the calls that look
    (`has_live_creation`, `describe_live_creation_status`, `meld_existing_spell`), and they build nothing.
  - `purge` ends only what the caller's scope may end: its own objects, a `unique` through the conduit that owns the
    spell, a lineage through its root, a cluster through its leader, and in a space its `many` and per-space objects.
    The next meld builds anew; a bound object is given again (*recovered*, run).
  - A warm meld is tuned and stays fast: the meld path and its lock stay as they are (D18).
  - Not promised: `async`, and a class check for `meld(an_object)`, which looks its class up by name (*recovered*, run).
- **What people see** (*recovered*, run, but for what is marked): nothing bound as asked: `KeyError`, which for a parked
  version names its index. A spell that needs a space, through a conduit: refused. A failing hook: `HookExecutionError`.
  A broken spell: the check's report, and in a dynamic world an incident (D25). A plan being replaced: the meld waits
  (D18). A root that ends: a dynamic world waits one second at most for melds inside (D21), an automatic one none, and a
  meld still running then fails. A constructor melding its own spell while a new plan is owed raises after 30 s (#295).
- **Always holds:**
  - In a dynamic world a plan is replaced only through the spell's gate: close, drain, replace, open, waiting 30 seconds
    at most for the melds inside (D18). A plan's own forms swap without the gate at its first meld (*recovered*, read).
  - Fixing one spell never stops the others (D17). One owed check puts every meld of its Book on the slower path (D34,
    #342).
  - In an automatic world nothing changes after conjure, and a meld takes no gate (D4).
  - A borrowed spell is checked against its owner's Book, whoever melds it first (*recovered*, read).
- **Threads** (D62, D63): Meld has one part for each conduit, used by all threads, and one for each spell space. A warm
  meld takes no build lock. In a dynamic world a meld is counted at a gate until its object is built. A thread waits,
  without a limit, for another's build of the same object, for a plan being made and at a held gate. Nothing runs beside
  the caller (*recovered*, read).
- **Cleanup** (D57, D64): the part of Meld that serves a conduit or space lets go of the Book's maps and hooks, ends no
  spell and no object, and raises when used after (*recovered*, read).
  | What | Who ends it | When |
  | --- | --- | --- |
  | A conduit's part of Meld | The conduit | A root's end, or a child's end for good. A return to the pool keeps it |
  | A space's part of Meld | The spell space | When the space is destroyed. It keeps it while it lies in the pool |
  | A spell's plan | The spell | When the spell is cleaned up, or the plan is made anew |
- **Used by, and uses:** used by Conduit and SpellSpace (the public calls), Spellbook, Binding Pipeline, SpellCompiler
  and ConduitWard; Conduit runs its checks through it. Uses Aether, AethericFrame, Spellbook, Binding Pipeline,
  SpellCompiler, Creations, Managed Spell Pools, DevOps Control Plane and Utilities (*recovered*, read).
- **How we'll know:** a check each: version and address; refusal; borrowing; broken and late-bound; one build;
  `override`; looking and purge; hooks; warm meld timed; rebuild; root end during a meld; a spell bound elsewhere.
- **Known differences:** (the ids are those of `bug_report.md`)
  - D83: a refusal for what nobody provides can come after other parts were built (M5).
  - D53: two classes of one name made by `type()` count as one class (M20), and a class named before it's defined is
    matched by name (B23).
  - D8: after a spell is removed and bound elsewhere, a meld that had looked it up still finds it at the old one (M17).
  - D35, D62: a bind that lands while a class is checked can be lost (B1), and a meld can be refused as broken when
    nothing is (B2). A fault that only the plan step finds raises an internal error and passes the next check (B22).
  - D18: melds queued behind a rebuild can wait past 30 seconds (B34); a whole Book's check waits 30, not one (read).
  - D21: a `unique` that is being built holds its root's end until its constructor returns (M14).
  - D17: a notch holds new melds of other spells on the roots that it seals (#439).
  - A transfer holds back no running meld: one can build a second `unique` that nothing ends (#410; B5).
  - D64: an object passed as `spell=` stays remembered, also in a scope back in its pool (M8).
  - D62: two threads can both make one spell's plan; if one fails first, melds of it can wait for good (B26).
  - D57: what serves a spell's melds once its plan is ready, and a plan built twice, are never ended (B19).
  - D83, D9: with the specialization setting (off by default), a missing input below a class melded once can pass: the
    constructor gets the `SpellContract` or `SpellMap` itself (M2).
  - A managed object lent into another class runs no activation hook; the epic records the yes for every meld from the
    pool (run; S15).
  - D59, D61: four places apply the warm-meld rule, conduit and space reach into Meld's private parts, and Meld reads
    private data of spells and Books (read). Writes across this border: `hld.md`, "Where the borders leak".
  - A scope or spell space ended while a meld builds in it can give that object to its next user (F1, F52).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`, as
  the whole system (D59, D61, D63); the spell's gate for a new plan (D18).
- **Details:** "Details: Meld Resolution Runtime" in `663_whole_design/meld_creations.md`; the draft checks are in the
  patch folder `439_meld`.
- **Why:** `decisions/INDEX.md`, D1, D4, D8, D9, D17 to D19, D21, D25, D33 to D35, D53, D83, D88, D93, D96 and D99.

### Component: Creations and SpellSpace

- **Signed off:** 2026-12-29, #459 and #476 (D43, D75), the first two promises. Other lines are signed where they name a
  decision or are marked *signed*. The rest is a draft in `system_docs/patches/active/438_creations/`.
- **Job:** keeps the live objects of each scope and ends them with it, in a fixed order. It doesn't decide whether an
  object gets built, or where. A spell space decides when its scope begins and ends, builds nothing itself, and melds
  through its own part of Meld (*recovered*, read).
- **Promises:**
  - Whoever gets a managed object gives it back, once. Melder trusts that: it keeps no record of who holds one, so
    an object that is given back twice can be lent to two holders (D43).
  - An object that was built with an `override` doesn't count against the limit while it's out. Once it's back, the
    pool can lend out more than its limit one time. When those come back, the surplus is closed, and the limit holds
    again (D75).
  - Each lifetime has one place (*recovered*, read):

    | Lifetime | The same object for | Kept and ended by |
    | --- | --- | --- |
    | `many` | nobody | the scope that melded it, when it has disposal methods; else not kept |
    | `unique_per_conduit` | one conduit | that conduit |
    | `unique_per_spell_space` | one spell space | that space, which alone can meld it |
    | `unique_per_conduit_lineage` | a root and its child conduits | the root |
    | `unique_per_conduit_cluster` | a cluster with a leader (signed, #598) | the cluster |
    | `unique` | every conduit that has the spell | the root that owns the spell |
    | `managed_spell_quantity` | its holder, until given back | the pool of the root that owns the spell |

  - An object belongs to the scope that built it: cleaning up its spell disposes nothing, and no object owns the `many`
    objects that it was given (D11). So a `many` built for a `unique` from a child closes with the child, and one built
    in a space closes with the space, though a longer-lived object holds it (*recovered*, run).
  - The exception: a `many` built for a pooled object belongs to it, and the pool ends it (signed, 2026-10-14, epic
    `managed_spell_quantity`). The parts of an `override` build stay with the scope that built it (*recovered*, run).
  - A scope that ends calls each kept object's disposal methods once, in a fixed order (D57): the bind's, with no
    arguments. A failing one stops no other, and all failures are raised together as one `ExceptionGroup`;
    `cleanup_lesser_conduits()` only logs them (*recovered*, run).
  - The newest object ends first, so a dependency outlives its users; a root ends its pools first (*recovered*, run).
    *Not kept today* when the dependency comes after its first user: a purge, an `override`, a notch, a new plugin or a
    transfer (#470).
  - Disposal methods that a bind names are called, whatever was bound (D54). *Not kept today* for an object that exists
    already, for what a function returns (#460), and for a name that only the object has (*recovered*, run).
  - A root's end ends its children and all its spaces, also those other threads hold, then its own objects. A child's
    return ends its children and empties its store. Leaving a space's block closes what it keeps (*recovered*, read).
  - A class bound again another way gets new objects, and the old ones keep their own disposal methods. A managed spell
    keeps its pool, whose objects take the newest binding's methods (*recovered*, run).
  - A transfer moves objects and disposes nothing (D16, but for D72), and is refused when a place is taken (D71).
  - When a loan ends, what the conduit keeps stays usable (D98). A new loan lets go, without disposal, of what was built
    on the `SpellContract` that it fills (D48).
- **What people see:** nothing when all goes well. A space that was left or closed refuses `meld` and `purge` with
  `SpellSpaceScopeError` until its pool hands it out again (F54). Leaving a space's `with` block out of order or on
  another thread raises the same error; `cleanup()` there raises nothing. A conduit that has ended for good says that
  it's cleaned, but `enter_spellspace()` and the contract calls fail with an internal error (K7). An object finished
  after its root ended is closed and the meld raises, mostly with an internal error (see Known differences). A cluster
  spell without a leader is refused (*recovered*, run).
- **Always holds:** a scope keeps at most one object of a `unique` kind, however many threads ask, and building or
  closing one object holds up no other (*recovered*, read). *Not kept today* for a `unique` function that returns
  `None`: it runs again, and that meld raises an internal error (#469).
- **Used by, and uses:** used by Meld and the code that SpellCompiler makes, which reads a store's records and place
  locks (that layout is promised to it), by Conduit, SpellSpace and ConduitCluster (they own stores), ConduitWard and
  Binding Pipeline. Uses Binding Pipeline, Managed Spell Pools, and Meld for a space's melds (*recovered*, read).
- **Threads** (D62, D63): one store for each scope, used by all threads: a short lock for its records, and one for each
  place while its object is built (a `unique` uses its spell's lock). One stack of open spaces for each thread. A space
  opened with `with` is for the thread that opened it (*recovered*, read).
- **Cleanup** (D57, D64): ending a store twice does nothing, and an ended store takes nothing new (*recovered*, read).
  | What | Who ends it | When, and in which order |
  | --- | --- | --- |
  | A conduit's store | The conduit | A root: at its end, pools first, then objects. A child: emptied at each return |
  | A spell space and its store | The space; its conduit | Emptied when left; destroyed when trimmed, or with the conduit |
  | A cluster's store | The cluster | When it's deleted, or with the world. A new leader keeps it |
  | A user's object | The store that keeps it | Its disposal methods run, then it's let go of; not yet for all (#460) |
- **How we'll know:** a check each: every lifetime; a failing method; order after a purge; disposal names by kind of
  bind; cleanup of a spell; a reused scope; a space left out of order; transfer and loan end; eight threads, one object.
- **Known differences:** none for the first two promises. Elsewhere #460, #469 and #470, above, and:
  - D57: an object of a class that takes nothing (`many`, per conduit or per lineage) that is built while its root ends
    is never closed (M13).
  - D57: Ctrl+C in a disposal method leaves the rest open, and a second cleanup does nothing (M9).
  - D54: a disposal name that only the object has is dropped at the bind (M18).
  - D64: with the specialization setting, after `purge` of a `unique`, a class melded before can go on handing out the
    purged, closed object (M1).
  - D59: the store takes apart the key that the Binding Pipeline makes, and takes a spell's private lock; a conduit and
    a space write each other's records of open spaces (read). No ticket.
  - A space ended, left or returned beside a meld can hand its objects to the next user (F1, F2, F52, F53, F54).
- **Made with:** as Meld Resolution Runtime (D59, D61, D63).
- **Details:** "Details: Creations and SpellSpace" in `663_whole_design/meld_creations.md`; the draft checks are in
  the patch folder `438_creations`.
- **Why:** `decisions/INDEX.md`, D43 and D75, built in Melder 0.2.8363. Also D11, D16, D48, D54, D57, D64, D71, D98.

### Component: Managed Spell Pools (ManagedSpellQuantity, ReleaseManagedSpell, ManagedSpellLease)

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** lends the objects of a `managed_spell_quantity` spell from one pool, and takes them back. It decides
  whether a lease is served, refused or waits, and when an idle object is closed. It doesn't build them (a meld does),
  and it doesn't know who holds one (*recovered*, read).
- **Promises:**
  - Whoever gets one gives it back. Melder never takes one back by itself, and one that isn't given back keeps its place
    until its root ends (D43). The signed lines on giving back twice and on `override` stand under Creations.
  - One injected into a constructor is a lease that its holder keeps for its life (signed, 2026-10-14, epic
    `managed_spell_quantity`). The end of that holder's scope gives nothing back: the holder's disposal method has to
    (*recovered*, run).
  - What it leased for an object that then wasn't built, or that another meld built first, Melder gives back itself:
    nobody got it (*recovered*, run; the second read).
  - `ReleaseManagedSpell().release(obj)` gives one back from anywhere. `managed_spell_meld` gives a lease, which gives
    back once, also when its `with` block ends with an error (*recovered*, read).
  - `elastic` never refuses; its limit, 256 unless set, is the most idle objects kept. `limited_quantity` refuses at its
    limit, and `queue` waits no longer than the set time. That comes before anything is built when the managed spell is
    what is melded; as a part of another, after that one's other parts (*recovered*, run).
  - A return runs the reset methods. When one raises, the object is destroyed, its place is freed, and the error comes
    out. Disposal methods run only when the pool destroys an object or ends (*recovered*, read). Not promised: an `async
    def` reset isn't awaited (*recovered*, run).
  - A pool ends with the root that owns its spell: idle objects are closed, and so are the `many` parts built for its
    objects, but not those of one built with an `override`. An object that is out stays its holder's (*recovered*, run).
  - A link that ends leaves a managed spell its pool (signed, #404).
  - Notching or cleaning up the spell destroys nothing; the pool keeps its objects until its root ends (signed,
    2026-10-14, epic `managed_spell_quantity`). Binding the class again with other settings keeps the pool and its
    objects (*recovered*, read).
  - A managed spell isn't transferred without its objects while one is out (D74). A pool that was left behind is ended
    when its spell comes back (D72).
  - A conduit's `purge` of a managed spell does nothing and returns 0, a space refuses it, and `meld_existing_spell`
    refuses one (*recovered*, run).
- **What people see:** `ManagedSpellExhaustedError`, which says what to do (*recovered*, run). A release of what no pool
  manages: `ValueError`. Several pools for one class: the active version's takes it; when that doesn't settle it, the
  error lists them, and `spell_id=` or `conduit=` picks (*recovered*, read). A release after the root has ended raises,
  and the object is the holder's. A root's own object whose disposal method gives a pooled one back makes the root's end
  report a failure (*recovered*, run).
- **Always holds:**
  - With `limited_quantity` and `queue`, the limit holds for the objects that the pool counts. Not counted: one built
    with an `override` while it's out (D75), and one given back that the pool never built (*recovered*, run). A limit
    that was lowered leaves the living ones (*recovered*, read).
  - One pool for each managed version in its root. A release finds the pools of living roots only. No lock of a pool is
    held while a constructor, a reset or a disposal method runs (*recovered*, read).
- **Used by, and uses:** used by the code that SpellCompiler makes, which takes idle objects and asks for a place; by
  Creations, which makes, moves and ends pools; by Conduit and Meld; and by programs through the calls above. Aether
  makes and ends the way back. Uses Binding Pipeline (the settings) and Utilities (*recovered*, read).
- **Threads** (D62, D63): one pool for all threads. Taking an idle object, and giving one back without reset methods,
  normally take no lock; `queue`, counting and trimming take a short one. One way back for the whole process, read
  without a lock. A lease is for one thread (*recovered*, read).
- **Cleanup** (D57, D64): a waiter of `queue` is woken: in an automatic world it's told that the pool is gone, in a
  dynamic one it gets an internal error (*recovered*, run). A pool lets go of its spell (*recovered*, read).
  | What | Who ends it | When, and what it lets go of |
  | --- | --- | --- |
  | A pool | The store of its root | First at the root's end: idle objects, newest first, then the others' `many` parts |
  | A lease | Its holder | At `release()` or the block's end; it lets go of the object and the pool |
  | The way back | Aether | With Aether, after the worlds; a program's `cleanup()` ends it early. It ends no pool |
- **How we'll know:** a check each: give back and lend again; lease on error; each mode at its limit under eight
  threads; a raising reset; root end with one out; rebind; transfer with one out; an injected pooled object.
- **Known differences:**
  - A lease taken for a `many` object that no scope keeps is never given back when its meld then fails; a limited pool
    stays used up (M3; open question 3).
  - A pooled object built with an `override` can be lent again with parts that are already closed (M4).
  - A managed spell space ended from another thread is lent to two requests, and one gets the other's object (F2).
  - Any code can end the way back with `ReleaseManagedSpell().cleanup()`, and then every release raises (run; M27).
  - D59: the code that SpellCompiler makes takes idle objects out of the pool itself, a write that `hld.md`, "Where the
    borders leak", doesn't list (read). No ticket.
- **Made with:** as Meld Resolution Runtime (D59, D61, D63).
- **Details:** "Details: Managed Spell Pools" in `663_whole_design/meld_creations.md`; the settings are in the guide
  "Managed spell pools: lease,
  release, reset".
- **Why:** `decisions/INDEX.md`, D43, D72, D74 and D75; the epic `managed_spell_quantity`.

### Component: Conduit Runtime (Normal and Lesser)

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** the scope in which spells are melded, and the public door to a conjured world: a conjure returns a root, and
  children are opened under it. It decides whether a scope may make a call, which stores its melds use and in which
  order it ends. It doesn't decide who may borrow, or how an object is built (*recovered*, read).
- **Promises:**
  - One Spellbook has one root. A child shares it, so it resolves what its root can (*recovered*, read).
  - After conjure, a Book's structure changes only in a dynamic world (D4). Only a root makes such a change, but a
    child can clean a spell up (*recovered*, run).
  - `notch_spell` makes another version active, and the borrowers of the index move with it (D33). A version that
    fails its check stays active, and the call raises (D14).
  - `cleanup_spell` retires one spell, where the world allows binding, after every loan of it has ended (D15). It
    ends those loans itself, waits for no borrower, and waits ten seconds at most for lending calls under way
    (*recovered*, read). The active version of an index that has parked ones is refused (D56).
  - When a scope ends, its children end first, then its spell spaces, then its own objects. All of it ends, also when
    a disposal method fails, and those failures are raised together. `with conduit:` does what `cleanup()` does
    (signed, the owner, 2026-09-27; children first also 2026-07-02, epic
    `flatten_lesser_conduit_ownership_to_root_star`). Another fault in an end for good is logged, but one in the
    logger itself ends it half way (*recovered*, run).
  - Ending a root is final. A child goes back to its root's pool and is handed out again. Its name and own hooks are
    cleared then (*recovered*, run). The pool keeps at most 256, and more than 20 only while new ones were needed
    lately (*recovered*, read).
  - A child can have a name, unique in its world, given at creation and gone with the scope (signed, the owner, epic
    `named_lesser_conduit_discovery`).
  - `upgrade_to_normal` makes a childless child a root: same id and objects, an empty Spellbook and the `default` link
    policy. The old spell ids stop resolving there (*recovered*, run).
  - The end of a root waits one second at most for the melds inside, and goes on (D21).
  - No change here adds anything to a warm meld (D18). A conduit has no DevOps calls: agents use their room (D27).
  - Not promised: anything through a reference kept after a scope has ended; a meld that runs while its scope ends;
    that a child logs to the logger that its caller passed (*recovered*, run).
- **What people see:**
  - A call that needs a root or a dynamic world raises before anything changes. On a child, `notch_spell` and the index
    moves fail with "identity must not be None" instead (K9; *recovered*, run).
  - After the end, calls raise "Conduit has already been cleaned", but `enter_spellspace()` and the contract calls and
    reads fail with an internal error (K7). A child back in its pool opens no child, and `link()` to it returns
    `False`, but not every call refuses it (*recovered*, run).
  - A meld that outlasts a root's end fails, mostly with an internal error (*recovered*, run).
  - A teardown's disposal failures arrive as one error group, after the scope has ended (signed, the owner,
    2026-09-27). A world's end only logs them (A1; *recovered*, run).
  - Some calls raise after the change stands: a notch whose version fails its check (D14), a bind or notch that research
    can't record (D78), and a bind, index move or lending change that a borrower can't follow (*recovered*, read).
- **Always holds:** a child never outlives its parent (signed, the owner, 2026-07-02), and an object belongs to the
  scope that built it (D11).
- **Threads** (D62, D63): one object for all. Any thread may meld and open children; a lock guards changes, and a meld
  doesn't take it. In a dynamic world a meld is counted in at the conduit's gate, a spell space's meld at its root's. A
  spell space belongs to the thread that entered it. `upgrade_to_normal` expects no other thread to use the conduit
  meanwhile. Not safe today: ending a scope while another thread melds in it (*recovered*, run).
- **Cleanup** (D57, D64): a second call does nothing until the child is handed out again. What is borrowed (the world,
  configuration, gates' control, Nexus; for a child also its root's Spellbook, pool and cluster view) is only let go
  of, but an ended child keeps its Crystallizer, MutationResearch and world name. What a meld finishes after its root
  has ended isn't kept: it is closed, but for a `many`, per-conduit or lineage object of a class that takes nothing
  (*recovered*, run).

  | What | Who ends it | When, and in which order |
  | --- | --- | --- |
  | A root | The program or its world | Clusters, gates (D21), ward and children, spaces, objects, Book |
  | A child | Itself, or its parent at its end | Children, spaces, objects, then the root's pool |
  | Idle children | The root's pool | At the root's end, or earlier when the pool lets them go |
  | Spell spaces and their pool | Their conduit | At the end of their block, or with the conduit |

- **Used by, and uses:** used by programs, rooms (whose DevOps commands use two private calls), Spellbook,
  AethericFrame, the Aether (which finds a conduit by its id), ConduitCluster, ConduitWard and Crystallizer. Uses
  Spellbook, Meld, Creations, ConduitWard, the conduit cloud and ConduitCluster (a root's end leaves them),
  AethericFrame, the Aether, the admission plane, DevOps, Crystallizer, MutationResearch and Nexus (*recovered*,
  read).
- **How we'll know:** a check each: a child resolves; root-only refusals; notch and spell cleanup; end order and
  failures; a reused child; names; upgrade; a root's end with a meld inside; after-end errors; a warm meld timed.
- **Known differences:**
  - The end of a root waits longer than one second (D21): for a `unique` being built (M14), and, when it leads a
    cluster, for melds in any member, up to 30 seconds (run).
  - A `many`, per-conduit or lineage object of a class that takes nothing, finished after its root has ended, isn't
    closed (D57; M13). A world ended beside named child scopes can freeze the program (A22).
  - A conduit's end calls `cleanup()` on a channel logger that the program only lent (D64; A13). A logger that fails
    can end a root half way (A11). A world's end raises no disposal failure (A1).
  - Ending a scope beside a meld isn't safe (D62): the scope's next user can get the other's object (F1, F53; spell
    spaces F2, F52, F54).
  - A child ended by another thread while it opens a child becomes its own child: its cleanup always raises, and its
    objects are never closed, against "a child never outlives its parent" (run; K23).
  - `cleanup_lesser_conduits()` logs its children's disposal failures and raises none, against the signed lines
    (run; K24).
  - A child's pause and first logger stay with it in the pool (M15, M22), and a call through an old reference ends
    the child's new use (M16). A notch or a leader's unelection lifts `disable_meld()` (B33).
  - The switch after conjure lets changes of structure through (B4). Linking off doesn't stop a cluster's links, and
    refuses `sever_link()` (B13).
  - It writes ConduitWard's and Meld's data, and at a notch moves the borrowed copies in the borrowers' Books (D59;
    `hld.md`, "Where the borders leak"). No ticket.
  - `remove_from_spell_index` leaves the moved version parked alone in an index of its own (D56; K10).
- **Made with:** the whole system's five methods and the free-threading page of `concurrency` (D59, D61, D63).
  Exception: the end of a root waits only one second (D21).
- **Details:** "Details: Conduit Runtime" in `663_whole_design/conduit_linking.md`; the patch folder `436_conduit`
  (not signed off).
- **Why:** `decisions/INDEX.md`, D4, D11, D14, D15, D18, D21, D27, D33 and D56.

### Component: ConduitWard and Contracts

- **Signed off:** 2026-12-29: D71, D72, D74 (#519) and the plan of wave 3 of #497. 2026-12-30: D86 (#552, with #557),
  D88 (#558), borrow all (#565) and blocking (#569). 2026-12-31: D97 (#598), D98 (#588, #603) and D99 (#602). These
  are the lines below with a mark. The rest of the entry is a draft in `437_conduit_ward/` and isn't signed off yet.
- **Job:** says who may borrow which spell from whom, with what permission, and how long a link lasts; moves a spell
  to a new owner; and holds a conduit's children. It builds nothing and closes nothing itself: ending its children
  ends their objects, and a transfer closes only what D72 says (*recovered*, read).
- **Promises:**
  - The end of a link, by a sever, by the end of its lender or by taking back a version, drops only what was
    borrowed through that link (#405). A managed spell keeps its pool (#404).
  - A managed object that somebody holds while the link ends goes back into its pool as always, because Melder keeps
    no record of who holds one (D43). The next pull lets go of it (#404).
  - At the end of a frame or of the Aether, a borrower ends before its lender, so a consumer is closed while what it
    uses is still open. In a ring, one of them closes after what it uses (#403).
  - A link that was there before a failed pull stays (#414).
  - A link knows who holds it: your `link()` until your `sever_link()`, each cluster that has both its ends, and a
    borrow that had to make it, while something of it is on it. It's severed when the last holder lets go and nothing
    is on it, index links included. `sever_link()` and the end of a root sever it whoever holds it (D97).
  - A borrower holds every part of what it borrowed: a borrow brings them, a `SpellContract` provider among them. A
    part that is blocked or can't be lent refuses the borrow. A part held by its id stops counting when the lender
    notches it; a shared index follows the notch (D99).
  - What a conduit has in its own creations stays usable after a loan ends, also as a part of something new. The lent
    spell itself is gone: it can't be asked for and nothing new is built from it. An object that is still held can be
    passed as an `override` (D98).
  - A transfer's target has to be a root, and anything else is refused (#478).
  - A transfer leaves no borrower with the spell from the old owner. With `force_unshare=False`, whoever
    borrowed it, or its index, holds it from the new owner afterward, with the same permission. When the new
    owner can't lend to one of them, the transfer is refused before anything changes (D86).
  - With the default, every loan of the spell that was made by hand ends, also one of a whole index or of a
    parked version (#557).
  - A lookup by `spell_id`, and the lists of what a conduit has on loan, answer with exactly that version, active
    or inactive, and never with another one. A meld still refuses an inactive one (D88).
  - A transfer in which an arriving object's place is taken raises before anything changes (D71). One exception: a
    managed pool that was left behind, and that nobody can lease from, is ended when the spell comes back. Its idle
    objects are closed, and the arriving pool takes its place. An object that is still lent out then belongs to
    whoever has it, and giving it back at the end of its `with` block raises an error that says so (D72).
  - A managed spell isn't transferred without its objects while one of them is out (D74). An ordinary transfer takes
    the pool along, so what is out goes back into it. Not covered: an object given back by its class after its root
    ended, or after its spell was cleaned up and bound elsewhere, can still go into another pool, and so can one
    that the caller built.
  - A link joins two roots of one dynamic world; `link()` on a link that's there makes it the program's, unless the
    policies now refuse to start it. A borrow needs a link to the lender (*recovered*, run).
  - A borrow takes one version, a whole index that follows the lender (D33), or everything, asked by the borrower only
    (D92) and including what is bound later; ending it returns what only it brought (signed, #565).
  - A lender blocks a version or an index, at the bind or later. Every borrower loses it at once and has it back when
    the block comes off (signed, #569; D90, D91). The narrower setting wins between `block_all`, `whitelist_all`, a
    spell and its index (D94). `inbound_only` and `outbound_only` only say who may start a link (*recovered*, read).
  - When sharing gives a class two providers, its next meld raises and names both (D96).
- **What people see:** a refused transfer raises before anything changes. For an object that is out, it says how many
  are out. For borrowers that the new owner can't lend to, it names each of them. A meld of a borrowed class is
  refused, naming the part, while the borrower doesn't hold one that it would be built with.
  - A failure after a transfer's move is taken back, and the error and an incident say what couldn't be (D16). One
    error comes after the transfer stands: a borrower of all of the new owner couldn't be given what moved
    (*recovered*, read).
- **Always holds:** a link is there for both sides or for neither (*recovered*, read). A version that is cleaned up
  leaves every loan first (D15).
- **Threads** (D62, D63): one object for all. Each conduit and each link has a lock, and two conduits' locks are taken
  in one order. Changes wait their turn in the admission plane (D23), but for a spell's cleanup (D2), a policy change,
  the lending after a block comes off or a late bind, and the removal after a version leaves an index: the locks order
  those. A root's end also severs its links without waiting (*recovered*, run). A spell's cleanup waits for loans
  under way, ten seconds at most (*recovered*, read).
- **Cleanup** (D57, D64): only its conduit ends it: it severs the links, ends the children, leaves its parent's list and
  the DevOps records, and lets go of the borrowed logger last. A link ends by the rules of its holders (D97), a loan
  with its link. A borrowed spell is only let go of. A second cleanup does nothing (*recovered*, read).
- **Used by, and uses:** used by Conduit, Spellbook, ConduitCluster, AethericFrame, Aether, Crystallizer and Nexus. Uses
  Conduit, Spellbook, Creations, ConduitCluster, AethericFrame, the Aether, the admission plane, DevOps, Crystallizer
  and Nexus (*recovered*, read).
- **How we'll know:** a check each: link holders; borrowed parts; after a loan; each way to borrow; blocks and
  policies; two providers; each transfer refusal; lookups by id; a failed borrow; a save and load of each loan.
- **Known differences:**
  - A borrow doesn't bring a part that the lender got after its last check of the spell, nor refuse it when blocked,
    and never brings a `SpellContract` provider; the meld refuses and names the part (D99; K11, K12).
  - A transfer that keeps loans is checked for link policies only: a permission the new owner can't give fails it after
    the move, and a `block_all` new owner that whitelists the spell is refused (D86; K14).
  - A transfer with `include_dependencies` moves the parts after the spell, so the new owner closes a part before its
    user, and a part left behind is closed while still used (K22).
  - A borrow that fails after its first loan has already let go of the objects that took that address through a
    `SpellContract`, and nothing closes them (D98; K17).
  - A sharing cluster links a conduit of another world and lends across (K13), against "two roots of one dynamic
    world". Binds of an aborted bind window never reach borrowers of all (S8).
  - The linked-conduit queries can raise while other conduits link or sever (D62; K20).
  - A meld beside a transfer can build a second `unique` that nothing ends, against D16 (#410; B5).
  - With `move_creations=False`, a parked version's object stays with the old owner and is closed when that ends,
    though D16 says that what is left behind isn't closed (run; K25).
  - At a world's end, an object in a cluster's store is closed after its lender (K8; noted on #403, which is closed).
  - A load brings a hand-borrowed index back as loans that don't follow the lender; the report says so (D30; K19).
  - It writes lending rules onto spells and indexes and two Spellbooks at a transfer, and works out a cluster's
    sharing itself (D59, D61). No ticket.
  - A cluster's share or strip that isn't admitted in time is skipped, and the call returns as if done (F50).
- **Made with:** the whole system's five methods and the free-threading page of `concurrency` (D59, D61, D63).
- **Details:** "Details: ConduitWard and Contracts" in `663_whole_design/conduit_linking.md`; `sdd_links.md`, and
  `437_conduit_ward` (not signed off).
- **Why:** `decisions/INDEX.md`, D43, D48, D71, D72, D74, D86, D88, D97, D98 and D99, and the plan of wave 3 on #497.
  Built in 0.2.8360, 0.2.8373, 0.2.8380, 0.2.8385 (borrow all), 0.2.8389 (blocks), 0.2.8400 and 0.2.8401.

### Component: ConduitCluster Auto-Sharing

- **Signed off:** 2026-12-29, #494 (D79), the lines on ending a cluster, approved with the plan of wave 5 of #497.
  2026-12-30, #518 (D95), on sharing everything; #527 (D85), on what goes back; #559 (D87), on a transfer; #549 (D89),
  on a deletion. 2026-12-31, #598, on several clusters and links (D97, D98); #599, on how a cluster shares (D100). The
  rest is a draft in `436_conduit/` and isn't signed off yet.
- **Job:** lets named groups of roots of one world share spells while they are members, and keeps one object of each
  cluster spell for a group. It builds no object itself (*recovered*, read).
- **Promises:**
  - A cluster shares by SpellIndex unless it's made to share by spell id; the setting holds for its life and is
    saved. What it shares by itself, its cluster spells or everything, carries every change in either setting: a new
    version, a later bind, a block, a transfer. A later bind is listed and saved at once (#619). A spell shared by
    hand follows its index too, or stays on the version shared when the cluster shares by spell id. A later joiner
    gets the same as the others, and stopping a share takes it all back from everybody (D100).
  - A conduit can be in more than one cluster, at most one of which has a leader. The others share their spells on
    top of it. A join that would give it a second cluster with a leader is refused and says which one to leave. An
    election is refused while a member is in another cluster with a leader, and names the member.
  - A spell that is unique per cluster is used only in a cluster with a leader, so a conduit has at most one set of
    shared objects. A lent spell that needs one is lent as any other, and is built in the borrower's own cluster with a
    leader, where the borrower holds that spell too.
  - Whoever leaves a cluster gives back everything that the cluster has lent it, and everybody does when it's
    deleted. What two conduits have shared by themselves stays. Nothing is let go from the store of the cluster with
    the leader: what it holds stays until it's purged. A version that the conduit's own index link also covers stays,
    until the index is unlinked (#605).
  - A cluster holds the link between two of its members, also before it has lent anything over it. A leave or a
    deletion never severs a link that was made with `link()`; a link that a cluster made is severed once no cluster
    holds it and nothing is on it (D97).
  - After a transfer, with or without `force_unshare`, the cluster lends the spell from the new owner when the
    new owner is a member, and lists it as who shares it. Otherwise its members no longer have it, and the
    call's report names them (D87).
  - A leave, join, election or unelection that meets the deletion of its cluster is refused with a clear error and
    changes nothing; one that started first finishes first (D89). A root that ends meanwhile waits for the
    deletion, at most as long as its world's limit for a claim. Past that it ends all the same, and one error is
    logged (the last two sentences: *recovered*, read).
  - `cluster.cleanup()` does all that `delete_cluster` does. A call that is refused changes nothing.
  - Only one thread ends a cluster: another `cleanup()` returns meanwhile, and `delete_cluster` by name raises once
    the cluster is off the list (*recovered*, run).
  - A default cluster shares its members' `unique_per_conduit_cluster` spells over the links that are there. To bring
    a part that another conduit owns, it links the borrower to that owner, member or not (*recovered*, run).
  - A sharing cluster (`share_everything=True`) links members as their policies allow and gives each what the others
    own, but what is blocked; a `block_all` conduit may join it (D95). In it, one spell isn't shared, stripped or given
    back by itself (signed, #518).
  - A saved world keeps the cluster's kind and members, and a load shares again; a room creates a default one (signed,
    #518).
- **What people see:** without a leader, a meld of a cluster spell raises (*recovered*, run). A sharing cluster's join
  that couldn't give something raises and names it, and the conduit is a member all the same (signed, #518). A default
  one doesn't say (K3). A link made between two members after both joined a default cluster shares nothing until
  `refresh_cluster_shares_for_conduit`, or a block or whitelist change of the lender; the refresh does nothing in a
  sharing cluster (*recovered*, run). A load elects no leader: until the program does, a cluster spell's meld raises,
  and the load report says so (*recovered*, read).
- **Always holds:** a root that ends leaves its clusters first, and the cluster's objects belong to the cluster, not to
  a member (signed, the owner, 2026-10-14). The leader and a hand share need not come from a member (*recovered*, run).
- **Threads** (D62, D63): one object for all, with one lock. Join, leave, election and unelection are each one change
  over every member, but a join claims only those that it saw before it waited (B32). A deletion waits for them, and
  is refused from inside one, from inside a meld while one runs, and from inside any meld when the cluster has a
  leader; it doesn't wait for shares by hand. The store is used from any thread (*recovered*, read and run).
- **Cleanup** (D57, D64): `delete_cluster`, `cluster.cleanup()` (D79) or the world ends it. In order: the leader steps
  down, members give back, it leaves the cloud's list, and the store ends last, with its failures raised together. At a
  world's end the roots end first, then the clusters, with no giving back, and failures are only logged. A member's
  view of the store is shut when it leaves. A second call does nothing (*recovered*, run).
- **Used by, and uses:** used by programs through the conduit cloud, rooms, AethericFrame (which owns them), a root at
  its end, ConduitWard at a transfer, Spellbook at a late bind and Crystallizer. Uses Conduit, ConduitWard, Spellbook,
  Creations, the admission plane, DevOps and Crystallizer (*recovered*, read).
- **How we'll know:** a check each: each kind's shares; both settings after a notch and a later bind; leave and
  deletion; transfer; one leader; deletion beside a change; what a join reports; save and load.
- **Known differences:**
  - A root of another world is taken in, and a sharing cluster links it and lends across the two worlds, against the
    signed rule of one world (2026-11-07; K13). While such a root is listed and a leader is elected, unelecting,
    deleting and the leader's leave fail with an internal error (K21).
  - A hand share beside a leave lends to the conduit that left (D85; K16). A leave or a deletion also takes back what
    a cluster lent whose name begins with this one's name and a colon (D85, D97; K15).
  - In a sharing cluster with a leader, a member's leave drops from the store what was built with its spells, and
    nothing closes it, against the line on that store (K1; open question 4).
  - A deletion refused as it takes back has already unelected the leader, so no cluster spell is melded until one is
    elected, against "a call that is refused changes nothing" (run; K26).
  - Against the lines on how it shares: a sharing cluster lists no later bind (#619 lists cluster spells only); a later
    joiner doesn't get the parts that `add_and_share_spell(link_dependencies=True)` gave while the cluster's setting
    is off (run; K27); and binds of an aborted window reach no member (S8).
  - A strip or a share that isn't admitted in time is skipped, and the call returns as if done (F50).
  - It binds and unbinds each member's view of its store, and the cloud writes its count of elections: writes into
    another part that aren't on the list of leaks (D59). No ticket.
- **Made with:** the whole system's five methods and the free-threading page of `concurrency` (D59, D61, D63).
- **Details:** "Details: ConduitCluster Auto-Sharing" in `663_whole_design/conduit_linking.md`; `436_conduit`,
  `518_cluster_shares_all` and
  `583_several_clusters`.
- **Why:** `decisions/INDEX.md`, D79, D85, D87, D89, D95, D96, D97, D98 and D100.
  Built in Melder 0.2.8367, 0.2.8372, 0.2.8375, 0.2.8380, 0.2.8393, 0.2.8400, 0.2.8402, 0.2.8409 and 0.2.8415.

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
- **Details:** "Details: Aether Singleton (Global Runtime)" in `663_whole_design/foundations.md`.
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
- **Details:** "Details: AethericFrame Services" in `663_whole_design/foundations.md`.
- **Why:** `decisions/INDEX.md`, D3, D7, D44 and D84; #403 and #496.

### Component: Transaction Admission Plane (Scope Acquisition)

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** decides which changes of one world may run at the same time: conjure, bind, link and unlink, borrow and give
  back, block and whitelist, cluster changes and leader elections, transfer, notch, index moves and checks of a Book.
  It writes the record of each change that it admits, but for a check. It doesn't make or undo a change, takes no
  claim for a meld (*recovered*, read), and doesn't keep two agents apart at a cleanup (D2).
- **Promises:**
  - Every request ends in one of three ways: it gets in, it waits, or it's refused with who holds the place (D23).
  - The wait has the world's limit, 30 seconds unless set. Set to infinity, it has none at a claim, but while a load
    runs the change raises `OverflowError` at once. A refusal names what was blocked and the ids of the changes that
    hold it (*recovered*, run).
  - A change gets all of its claims or none (*recovered*, read), and a start that fails after taking them gives them
    back (signed, #564).
  - A check of a Book and a change that claims the Book don't run side by side, except where changes after conjure
    are switched off: there a check claims nothing. While a late bind compiles, binds go on, and only a check waits
    (*recovered*, run; #531).
  - While a load runs, a change that another thread starts waits, in every world, and is refused past the limit. One
    that already waited when the load began, and `cleanup_spell`, aren't held back (*recovered*, run; in part read).
  - Bind windows, and calls that join an open window: see Details.
  - A notch closes the gates, waits up to 30 seconds for the melds inside, changes, and opens them (D18). The gates are
    those of the conduits it touches, and open again on every way out; an unelection does the same (*recovered*, read).
  - A change made from inside a constructor that would have to wait for that meld raises at once, and the error says
    why (signed, #473).
  - Not promised: an order among waiting changes, the claim names that errors print and `scope_keys` takes, or that a
    window claims what is later done inside it; `scope_hashes` does nothing (*recovered*, read).
- **What people see:** while waiting, the call blocks. A window, bind, link, transfer or notch that isn't admitted
  raises a `RuntimeError`, and nothing of it has changed (*recovered*, read). A call that lends can raise after its
  change committed, and the loan stands (*recovered*, run). A world that forbids a kind of change refuses it at once,
  but "no changes after conjure" doesn't stop a notch, an index move, a lending change, a new link policy,
  `validate_resolution()` or `upgrade_to_normal()` (*recovered*, run; adding to an index read; B4). A notch or an
  unelection also opens a gate that the program closed with `disable_meld()`, and the paused melds run (*recovered*,
  run). A window that is never ended keeps its claims until the world ends, and every later load fails (*recovered*,
  run).
- **Always holds:**
  - An exclusive claim is never held by two changes, and nobody waits for a claim while holding a lock of this part
    (*recovered*, read).
  - No meld takes a claim (*recovered*, read). Slower binds are fine, so that melds stay fast (D18, D23).
- **Threads** (D62, D63): one for a world, for every thread; claims, open changes and records sit behind locks. A thread
  may have several open windows, each with its own claims, and only that thread can end them (*recovered*, read).
- **Cleanup** (D57, D64): it holds the open changes and their claims, and borrows the mirror, the load gate and the
  record list. A change releases its claims when it ends, well or not. The DevOps Control Plane ends this part: open
  changes are dropped, neither finished nor undone, and then the claims, which wakes whoever waits (*recovered*, read).
- **Used by, and uses:** used by Spellbook, Conduit, ConduitWard, ConduitCluster Auto-Sharing, AethericFrame (its
  limit), the Aether (counts open changes) and, through public calls, the Crystallizer, Nexus and users. Uses DevOps'
  mirror and gates, and the load gate. `cleanup_spell` stays outside (D2), and so do melds (*recovered*, read).
- **How we'll know:** in, wait or refusal naming the holder; all claims or none, also after a failed start; two
  unrelated changes at once; a check beside a bind and a notch; a load holding others back; a bind in an `except` block
  and a failed window: checked, marked, lent; a window inside another kind's; a refused joined call; one end by the
  owning thread; gates open after a failed notch; a paused conduit and a new child beside a notch; no claim left over.
- **Known differences:**
  - D13, D35, D78: a late bind made while the thread handles an exception counts as failed: it isn't checked in the
    same call, marks nothing, and what research can't record doesn't raise (run; the last read; open question 1).
  - The owner's direction of 2026-12-20 (#209) has `validate_resolution()` repair what a failed window left untold. It
    looks only at marked classes, so it doesn't (run; S7).
  - D23: a joined call claims nothing that it touches beyond its own conduit, and a cluster or lending change claims the
    members and links that it saw before it waited (run; B10, B32).
  - D23: a conduit's window of a kind other than bind, link, unlink or transfer joins whatever window its thread has
    open. When the kinds differ, leaving it raises and the outer window stays open with its claims; so does a joined
    call that is refused while it claims more. A cluster share, strip or refresh, also through an unblock or whitelist,
    inside a window of another kind leaves that window open after its block (run, in part read; B28, B29; question 4).
  - D18, D26: a `notch_spell` inside a hand-opened notch window joins it: no gate closes, and its record names no
    spell, index or reason (run; B27).
  - #473: a bind or link from a constructor doesn't raise at once when another thread's notch waits for that meld: both
    wait until one gives up at the limit (run; #516).
  - D17: a notch holds new melds of other spells on the conduits that it closes, as long as it runs (run; #439).
  - D62: a child conduit made while a notch or an unelection waits isn't held (run; B33), and an index move or a
    transfer doesn't pause running melds (#410).
  - D62: a thread that waits for a change while the Aether is cleaned up gets an `AttributeError` about an internal
    field, not a clear error (run; A4).
  - D57, D64: an ended window is left to Python (read; B14).
  - D59, D61: who claims what, and who pauses melds, have more than one owner; conduits and Books build or read claim
    names themselves; the Aether counts open changes through a diagnostic read (read; no ticket).
  - D23: with changes after conjure switched off, a check claims nothing, so a notch runs beside it (run).
  - A cluster share or strip that isn't admitted in time is skipped, and the call returns as if done (F50).
- **Made with:** the methods of the whole system (D59, D61, D63). One claim table for a world, all or nothing, waiting
  outside it. A class plans each kind of change that Melder opens itself; cluster shares and most hand windows use none.
- **Details:** `663_whole_design/change_control.md`, "Details: Transaction Admission Plane".
- **Why:** `decisions/INDEX.md`, D2, D7, D13, D14, D18 and D23; #209, #361, #372, #473, #483, #531, #564.

### Component: DevOps Control Plane

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** knows, for one world, what is valid, what owes a check, what is broken and what was changed, and what each
  class depends on. It keeps the mirror of what is live and linked, and the creation gates. It decides whether a Book's
  melds must check first; the checks give the verdicts (*recovered*, read). It repairs nothing, and doesn't manage
  agents (D2).
- **Promises:**
  - A change marks the spell, and the next meld reads the mark. There is no list of work to do (D35).
  - A Book has one flag for "a check is owed" (D34). It's also up during a late bind's window (*recovered*, read).
  - In a dynamic world, every broken spell has an incident, and the root cause has one that the others point to.
    Melder opens and closes them. An automatic world has none (D25).
  - A failed late bind or notch stands, and has its incident (D13, D14, D25). So does what a failed transfer couldn't
    take back (D16).
  - Each class that takes what a cleanup removed owes a check, and is listed (D20; signed, #387). The class's next
    passing check closes its incident (signed, #387). What is built further up is marked, not listed (*recovered*, run).
  - The last 256 changes of each world, and its latest 256 closed incidents, are kept in memory (D26). An open incident
    is never dropped (*recovered*, read).
  - Agents reach it through their room: a capability or a codegen room, for the conduits that its Rift gives (D27).
    `devops_list_incidents` reads. `devops_validate_pending` runs the checks of the "owes a check" incidents; other
    marked classes are checked at their next meld or by `validate_resolution()`. A room has no command that opens,
    closes or labels an incident; the checks that it runs open and close them (*recovered*, run).
  - A change that the plane admits leaves one record, also when it failed; a check leaves none (see Details).
  - Not promised: incident numbers that are unique across worlds, and anything reached through a found world. There a
    program gets the live incidents, which it can label and close (*recovered*, run).
- **What people see:** with no check owed and nothing broken, the flag is down, and no incident is open but one that
  points to a cause or owes a repair. A healthy late bind or notch of a class that can be built leaves an incident
  until its check runs (*recovered*, run). The meld that finds a class broken names the incident and its Book, but not
  for a fault that only the plan or blueprint step finds (B22, B25); later melds raise the reasons without naming it
  (*recovered*, run).
- **Always holds:**
  - Only this part writes a Book's flag, from the open reasons, in one step with the change to them (*recovered*, read).
  - Incidents give no verdict and set no flag. A meld that reports a failure reads them, to see whether a cause already
    has one. Change records decide nothing, and no meld reads them (*recovered*, read).
- **Threads** (D62, D63): one of each for a world, for every thread. Each store guards its own data (the gate register
  by single steps). Reads of records, and a room's reads of incidents, give frozen copies (*recovered*, read).
- **Cleanup** (D57, D64): it holds the verdicts, incidents, records, gates and mirror. A root's end closes the gates of
  its conduits and of its own Book's spells (never a lender's) for good, gives the melds inside one second, and goes on
  with a warning (D21; which gates *recovered*, read). The world ends this part after its conduits and clusters:
  verdicts, incidents, the admission plane with the records, flag and gates, then the mirror. A removed index takes its
  verdicts and gate along, and its incidents close (*recovered*, read). Afterwards conduits refuse clearly, and parts
  held from before raise, some with an `AttributeError` (*recovered*, run).
- **Used by, and uses:** used by AethericFrame, which owns it, the Aether, Spellbook, Binding Pipeline, SpellCompiler,
  Conduit, SpellSpace, ConduitWard, ConduitCluster Auto-Sharing, Meld, MutationResearch and Nexus rooms. Uses the
  Transaction Admission Plane, which it owns, and reads Spellbook, Binding Pipeline and SpellCompiler. Into a Book it
  writes only the flag.
- **How we'll know:** one mark and one next-meld check per change; flag up and down around each reason; one incident
  per cause, with pointers, none in an automatic world; the failed bind, notch, transfer and cleanup each listed; a
  healthy late bind's incident closed by its check; 256 kept; rooms list only their conduits; one record per change,
  none for a check or a refused request; a root's end with a meld inside; nothing left after a conduit and a world end.
- **Known differences:**
  - D26 isn't built in full. Only a notch records why, a bind doesn't name its spell, and no room command and no call
    meant for programs reads the records. Creating a cluster, a new link policy and the links that a root's end cuts
    leave no record (#371). Nor does deleting an empty cluster.
  - D34: an incident that owes a repair after a failed transfer, or points to a cause, can be open with the flag down
    (#475; open question 6).
  - D20: a lender's end, or a loan given back or severed, lists nothing for the borrower's classes (run; B44).
  - D2, D13, D14, D25: a fault that only the plan step finds resolves the incident, and the class can't be melded
    (B22). A late bind inside `except` gets no incident until a meld (B20).
  - D35, D62: a late bind that lands during a class's check can have its mark overwritten by that check, and
    `validate_resolution()` doesn't repair it (run, in a forced order; B1).
  - D62: a meld that meets a late bind of what it takes can be refused as broken, with an incident, although the next
    meld builds it (run; B2; open question 2).
  - D13, D14, D25: a fault that the wiring step refuses, such as a `SpellMap` default on a definition-only class with
    an `override`, opens no incident and marks nothing broken; such a notch is undone (run; B6).
  - D25: a cycle closed by a late bind marks only one of its classes (run; B25).
  - D21: a root's end waits as long as a rebuild of one of its spells does (30.5 seconds in a run), and stops waiting at
    once when one of its children ends for good during the wait (run; M14).
  - D57, D64: a conduit's check hook (which keeps its Book), map of roots, failed-transfer notes and the mirror's notes
    of its changes outlive it until the world ends, as does a retired version's view. The verdicts are ended twice,
    and replaced parameter records are left to their readers, as #209 decided before D57 (run and read; B3, B14).
  - D59: checks, melds and transfers set verdicts on this part's objects, the flag goes into a Book through a private
    method, a commit reads private data of other parts, Nexus reads the topology through a spell's private field, and
    a found world reaches the mirror's writing calls (read; no ticket).
- **Made with:** the methods of the whole system (D59, D61, D63). Verdicts and marks for each index, a flag for each
  Book, a gate for each conduit and spell index, bounded lists in memory, frozen records.
- **Details:** `663_whole_design/change_control.md`, "Details: DevOps Control Plane".
- **Why:** `decisions/INDEX.md`, D2, D13, D14, D16, D20, D25, D26, D27, D34 and D35; #209, #372, #380, #386, #387,
  #475, #529.

### Component: DevOps Information Strategies

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** answers questions about one world from the mirror, when a caller asks: which changes are open, what a cluster
  reaches, what a conduit is tied to (which a transfer from it could touch), a summary of the world, and whether the
  mirror agrees with itself. It decides nothing and changes nothing (*recovered*, read).
- **Promises:**
  - A built-in check answers with ids, names and numbers, and no live object, so an answer may be kept
    (*recovered*, read).
  - An answer is put together from several reads of the mirror, so while changes run, its parts can come from different
    moments. Only the audit reads in one go (*recovered*, read).
  - Every answer but the audit's says how old the reported facts under it are. A failed change, and what happens
    outside a change, don't renew them (*recovered*, read).
  - Asking for a check that doesn't exist raises `NotImplementedError`. One that needs an id or an axis raises
    `ValueError` without it. A run that fails isn't counted (*recovered*, run).
  - Nothing runs a check by itself. Who wants one pays for it (*recovered*, read).
  - A program that finds a world can run the checks, add one, or replace a built-in one by its name, for every caller in
    that world. Nothing checks what it adds (*recovered*, read; running them run).
  - Not promised: that the mirror matches the live world. The audit compares the mirror with itself only
    (*recovered*, read).
- **What people see:** nothing, unless a program runs a check. No part of Melder and no room command reaches them
  (*recovered*, read).
- **Always holds:** a built-in check only reads the mirror (*recovered*, read).
- **Threads** (D62, D63): one catalog for a world, for every thread, with no lock. The checks keep nothing between two
  calls (*recovered*, read).
- **Cleanup** (D57, D64): it holds the checks and their counts, and borrows the mirror. It has no cleanup of its own:
  the mirror drops it when the world ends (*recovered*, read).
- **Used by, and uses:** used by no part of Melder. Uses the mirror of the DevOps Control Plane, by its reading calls.
- **How we'll know:** each check on a known world; ids only; the age shown; an unknown name and a missing id; nothing
  changed by a run; counts right with several threads.
- **Known differences:**
  - D62: when several threads run the same check at once, its count can come out too low (run; B16).
  - D64: it has no cleanup, and what it holds is left to Python (read; no ticket).
- **Made with:** the methods of the whole system (D59, D61, D63). A list of checks by name, each a class without state.
- **Details:** `663_whole_design/change_control.md`, "Details: DevOps Information Strategies".
- **Why:** not on record. #433 looks at these objects.

### Component: Aetheric Mediator Plane

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** decides which changes above the worlds may run side by side: creating a world, loading a checkpoint and
  loading a formation. It builds and loads nothing itself (*recovered*, read). It stands above the planes of the worlds,
  and doesn't replace them (D24).
- **Promises:**
  - A claim belongs to an identity, one actor on one thread. A call inside its own open change joins it. A call of
    another identity gets in only when it names that change (D22). A call from another thread is refused even then
    (*recovered*, run).
  - A joined call never waits: it gets its claims at once, or is refused. It's also refused when it needs a stronger
    claim on something that the change already holds (*recovered*, read).
  - What a joined call adds stays until the whole change ends. A change is committed from its outermost level only;
    failing it from any level ends it and frees its claims (*recovered*, run).
  - A load keeps its claim as long as it runs (D37).
  - Finding a world that exists never waits. Creating one on another thread waits for a load, 30 seconds at most, and
    is then refused (D37).
  - A formation load given no target world holds every world, even when the saved formation names one (signed, #209).
    A load's worker threads create its worlds without a claim of their own; the load's claim covers them (signed, #209).
  - Loads run one at a time. A load that holds every world waits for the creations under way, 30 seconds at most, and
    is then refused (*recovered*, run).
  - A change waits at most 30 seconds for its claims, and nothing configures that. A waiting change tries again at each
    release, and at least once a second. Every way a change ends releases its claims (*recovered*, read).
  - Not promised: an order among waiting changes; the claim names that refusals show, such as `world` and `frame:shop`;
    anything across processes, since claims live in one process's memory (*recovered*, read).
- **What people see:** while a load runs, creating a world that the load holds blocks. A refusal is a `RuntimeError`
  that names what is held and by whom, and nothing was built. A call that needs a new world, such as Nexus creating
  one, and waited while a load made it raises that it exists; a Spellbook that names it gets that world. When the
  Aether is cleaned up, whoever waits gets an error (*recovered*, run).
- **Always holds:**
  - A request gets all of its claims or none, and a claim never blocks its own identity (*recovered*, read).
  - It doesn't depend on the Aether (D24), and on no other part (*recovered*, read).
- **Threads** (D62, D63): one for the process, for every thread; claims and open changes sit behind locks. Each thread
  has its own open changes. Only joining checks the thread: code on another thread that holds an open change can end it.
  Melder's two callers use a change only on its own thread (*recovered*, run; the callers read).
- **Cleanup** (D57, D64): it holds the claims, the open changes and a few facts about them. An identity belongs to its
  caller, who ends it only after the changes that hold its claims have ended (*recovered*, run). The Aether ends this
  part early, before the worlds, so that whoever waits wakes up: what borrows goes first, then the open changes, and the
  claims last. Open changes are dropped, neither finished nor undone (*recovered*, read). While the Aether ends,
  creating a world is refused; afterwards a new Aether, with a new plane, serves (*recovered*, run).
- **Used by, and uses:** used by the Aether and the Crystallizer. A program can reach it as
  `Aether().aetheric_mediator`, marked internal; a claim taken that way holds back loads or new worlds like any other
  (*recovered*, read). Uses only Melder's shared helpers (*recovered*, read).
- **How we'll know:** join by the same identity, refused across threads; a nested call that never waits; a failure from
  an inner level; the load's claim from start to end; a birth that waits, then is refused; another world born beside a
  targeted load; finding a world that never waits; no import of the Aether; waiters woken and claims free at the end.
- **Known differences:**
  - D22: every world created outside a load is claimed under the Aether's one identity, whatever the thread. Two at once
    share their claims, and the first to end releases both, so a load can start while the other world is still being
    made. Kept as it is by the owner on 2026-12-19 (signed, #209).
  - D37: a load into one named world holds that name only, so any other world is created at once (run; open question 5).
  - D57, D64: a finished change is ended by nobody, and one ended from another thread stays on its opening thread's
    list (run; B14, B18).
  - D62: a world creation that the end of the Aether overtakes fails with an `AttributeError` about an internal field
    (run; A4).
  - D59: the Aether writes the input name of the world-creation plan itself, so a rename there would change what
    creations claim, without an error (read; no ticket).
- **Made with:** the methods of the whole system (D59, D61, D63). A claim table of its own, with the same three kinds of
  claim as in a world, and one class for each kind of work. Plans for five more kinds of work, a list of subsystems, and
  undoing a failed change or leaving it in place are there; nothing uses them (*recovered*, read).
- **Details:** none.
- **Why:** `decisions/INDEX.md`, D22, D24 and D37; the owner's direction of 2026-07-31 for a light plane that the
  Aether hosts; #209 and #382.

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
- **Details:** "Details" in `663_whole_design/crystallizer.md`; the canvases `crystallizer_recording.md` and
  `crystallizer_loading.md`, not signed.
- **Why:** #616, #625, #539, #621, #628, #660, #661; `decisions/INDEX.md`, D28, D29, D37, D38, D40, D69, D70, D73,
  D76, D77, D80, D81, D92, D100. Built in Melder 0.2.8410, 0.2.8413, 0.2.8420 and 0.2.8422.

### Component: MutationResearch

- **Signed off:** 2026-12-29, #402 (D78), the first three promises, approved with the plan of wave 5 of #497. A line
  that names a decision, or is marked signed, is signed by it. The rest isn't signed yet.
- **Job:** it derives, and doesn't act. It answers from what the Crystallizer holds: which version is active, how two of
  them differ, and how far a change reaches. It works in dynamic worlds only (D41). It decides what its history holds,
  and must never bind, notch or run anything. A *version* is a class, function or object as bound (its spell_id);
  a *lane*, a line of work in a *set* (one history); a *composition*, versions kept together (*recovered*, read).
- **Promises:** (the first three are D78's, word for word)
  - When research can't record a bind, a parked bind or a notch, the change is finished, and then the call raises: it
    says what is bound, that research has no record of it, why, and the way out. A window records every bind that
    research can record, and its error names each that it couldn't; a failed check of the window doesn't hide it.
  - A call that would make research fail, such as staging a parent that isn't declared, or joining the lane "default",
    is refused.
  - It holds for research alone. What the Crystallizer and Nexus do when they can't hear of a change is open.
  - Noting a bind costs the same however long the history is. A set keeps past states of its lanes to wind back to, at
    most 64, and a bind or a composition keeps none by itself (signed, #331).
  - While it's on, the set "default" notes each version bound or parked (`bind_inactive`) in a dynamic world, once, and
    each notch. One bound before it was on, or before its world was dynamic, waits for a notch, a new bind or a
    declaration (*recovered*, run).
  - A move between indexes, a transfer, a link and a retirement aren't noted (*recovered*, read).
  - A version stands in at most one lane of a set. A join moves it. A wind back puts it back where it stood, or takes it
    out, and then it can be filed again. The lane "default" is never joined away or archived (*recovered*, run).
  - Only what somebody stages or declares is a parent; a notch sets none. Staged parents and the campaign label are one
    for the process. The label goes on what MutationResearch files and on compositions made through it; parents go to
    the next version it files, by a bind, a notch or `record_world_entry`, and are staged again when handing that one
    to the Crystallizer fails (*recovered*, run).
  - A set can be wound back to a kept state; its events aren't. A version declared later loses its place, though it
    stays live (*recovered*, run).
  - Code, differences between versions, impact (what a change would touch) and drift (files changed since) need the
    Crystallizer on; history and differences between compositions don't (*recovered*, run).
  - It shows saved code when there is any, else today's file, marked so. A synthesis (a candidate text made from two
    versions) and a preview only read text (*recovered*, read). Not promised: that "identical" means equal code
    (*recovered*, run).
  - After each change while research and the Crystallizer are on, the Crystallizer gets each set's lanes, kept states
    and newest 200 events. A restart alone brings none of it back (*recovered*, run).
  - A load that brings research refuses while it's on (D73). A failed load switches it off again, with the research that
    it held before (D73, #517). Into a program where it's off, a load replaces the settings, and every set when the save
    holds sets, without naming what went (*recovered*, run).
- **What people see:** while it's off, binds note nothing and room commands raise, but its own calls still answer and
  declare (*recovered*, run). An unknown set, lane or state raises, and says so (*recovered*, read). Ending it isn't
  switching it off: no new Spellbook can be built afterwards (#504); `deactivate()` switches it off.
- **Always holds:** nothing in it changes a world (D41). No meld reads it. Every set that `create_research_set` makes
  has the lane "default", and a wind back keeps it; a set read back from a record can lack it (*recovered*, run). A
  wind back to an address that isn't kept raises, and still drops the oldest kept state (R15).
- **Threads:** one object for all threads. Each set changes under its own lock, and the root's own values under one
  (*recovered*, read). Changes reach the Crystallizer one at a time, inside the caller's call and with no time limit, so
  a slow store handler of streamed changes holds up every notch and every bind of a new version (*recovered*, run).
- **Cleanup** (D57, D64): it owns its sets, comparison engines, synthesizer and settings, and borrows the Aether and the
  Crystallizer. The Aether ends it after the worlds and the Crystallizer. It ends sets, engines, synthesizer, then
  settings, without waiting for calls under way; later calls raise; `deactivate()` ends nothing (*recovered*, read). A
  lane or record that a caller holds is dead after a wind back or when its set is replaced (*recovered*, run).
- **Used by, and uses:** programs and agents, Spellbooks (to note), a load, rooms (34 research commands in a codegen
  room, the 21 that read in a capability room, none in a static one; set "default" only, and only versions that a
  linked world holds: AR Runtime Surface, #615) and their frame viewer. It uses the Aether, to read the live worlds,
  and the Crystallizer. Nothing else (*recovered*, read).
- **How we'll know:** a check for each promise, among them: noting (none while off), one lane, a wind back, D78's
  refusals, each comparison's verdict, a bind's cost as the history grows (#331), a load that refuses, fails or
  replaces, a slow store handler, reads beside a wind back, and calls after the end.
- **Known differences:** #723 lists the bugs among these; the others have no ticket. F35 and F47 to F49 of
  `bug_report.md` are faults here (#731); so is F55, on comparisons.
  - D78: not every call that makes research fail is refused. After a wind back that takes a staged parent away, new
    binds raise until `clear_staged_ancestry()`, and the way out that the error names fails too. Binds also raise after
    reading in a set without the lane "default", or after a caller ends the set "default", where the way out fails
    too (run).
  - D78, D62: beside a load that replaces the sets, a bind can stop halfway (the Book has the spell, its world doesn't)
    or raise that it has no record, and a notch can leave borrowers on the old version (bind run, notch read).
  - D62: a read that meets a wind back or a load can fail with an internal error (run).
  - D41: which version is active is read from the live worlds, automatic ones too, not from the Crystallizer (run).
  - D1: with the Crystallizer on, activating the settings records research as on, so a world saved before research was
    ever switched on switches it on when loaded (run). With strict uploads, a store that fails during a late bind
    leaves it half done (run).
  - D57: replaced settings aren't ended, nor is what was built from a record when reading it fails partway (read).
  - D59: research reads private data of the Aether and the Crystallizer and works out drift itself; other parts reach it
    through the Aether's private data; the Crystallizer reads a set's saved form; a set hands out live lanes and events,
    whose direct writes skip the record; errors carry only text (read).
  - #331: with changes streamed, each noted bind describes the whole history again (run).
- **Made with:** `principles/information_hiding`, `domain/responsibility_driven`, `contracts/a_package_for_others`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` (research starts no work) and the free-threading
  page of `concurrency`. Patterns: one per process (one history); a list of events that only grows (its order holds);
  ids made from content (equal content, one thing); comparisons that an engine of one's own can be given more of.
- **Details:** `663_whole_design/mutationresearch.md`, "Details: MutationResearch", and the canvas
  `mutation_research.md` (a draft).
- **Why:** `decisions/INDEX.md`, D41, D73 and D78; #331, #504 and #517. D78 built in Melder 0.2.8367.

### Component: AR Runtime Surface (Nexus, Rift, RiftSpace)

- **Signed off:** 2026-12-28, #504, ending Nexus; 2026-12-29, #495 (D79), cleanup, with the plan of wave 5 of #497;
  2026-12-30: research (#428, #615), the live room (#428, #594), tokens (the plan of their repair), and the access
  rules and cleanup lines of the Nexus patch (#419). The rest isn't signed, unless a line says so.
- **Job:** Gives agents and tools a room on a live world. A room is a container of policies and features. Through them,
  the user decides how tools work with it, and Melder makes that easy (D51). It's no protection against code that means
  harm (*published*). Nexus decides which worlds a room may link and how many, who gets into a room, and what a room
  holds and when that ends; for a world that Nexus made, the world mode decides who reaches it. It doesn't decide what
  the rules say (*recovered*, read).
- **Promises:**
  - The kind of room says how much an agent may change (D52). A static room uses the objects that exist already, and
    creates none. A capability room also creates objects and links. A codegen room runs code as well.
  - A room is live, static rooms too: what is in a linked world shows in the room and can be used there, under its
    rules, with no refresh by anybody. What has gone leaves the room, and no call fails because it went (signed, #428
    and #594). Nothing is shown or used in a room before the room's rules have judged it, however new it is (signed,
    #428).
  - A room reads a version of a spell only while a world that it's linked to holds it (signed, #428).
  - A room's research answers only for versions that a world the room is linked to holds, active or parked. Naming
    another one is refused, and no list gives out its id (signed, #428 and #615).
  - `rift.cleanup()` does all that `remove_rift` does: it waits for the threads that are inside, up to the configured
    time, and raises when they stay. A world that Nexus made for its rooms ends with its last room. A direct cleanup
    isn't refused (signed, D79).
  - When a room token is required and none is set, every call that needs it is refused, and the error says how to set
    one (signed, 2026-12-30).
  - Several agents may use one room at once; what they do to each other's names is theirs to sort out (#274, D2).
  - Nexus makes worlds for rooms, each with a first conduit: one for all rooms (the default), several shared by name,
    or one for each room, no more than the setting allows, 1 unless set (*recovered*, run).
- **What people see:**
  - Until Nexus is configured and on, no room can be made. Switched off again, it refuses to make, fetch, list or
    remove rooms, to link worlds and to make or reach its own worlds; open rooms go on with all their commands
    (*recovered*, run).
  - A link whose checks fail changes nothing in the room. One whose rules can't be built, for any linked world, raises
    and leaves the new world linked and counted; its reads raise until they are built (*recovered*, run).
  - A read beside a link can fail with an error that it can retry (signed, #274). A link waits for no call. Not
    promised: that two links at once both hold (*recovered*, run).
  - A world that ends isn't reported: it keeps its place, and until a world of its name exists again its rooms can't
    link another world or refresh all their worlds. No world can be unlinked (*recovered*, run). Open on #312.
  - Whoever ends Nexus on its own and goes on has broken the program; a new Spellbook then gets an error that says what
    to do (signed, #504). A running world that rooms may see raises `AttributeError` at its next late bind, child scope
    or root end (*recovered*, run).
- **Always holds:** one Nexus in a process; one room for each Rift, whose kind never changes. A registered room has one
  way out, which gives back its name, gate and places in the limit together (*recovered*, read).
- **Used by, and uses:** Used by the program, agents, tools, room code and the Aether, which makes and ends it;
  Spellbook and Conduit publish into it. Uses Nexus Descriptor And ACL Managers, the Aether, AethericFrame, Binding
  Pipeline, Spellbook, the spell examination profiles, Conduit, ConduitWard, Crystallizer and, through a room, Meld,
  DevOps, ConduitCluster and MutationResearch. The rest is forbidden (*recovered*, read).
- **Threads** (D62, D63): one Nexus for all threads, with one lock; one room for all its agents; its gate admits each
  thread with one gate ticket. A removal waits for the calls inside and refuses new ones (signed, #274), 30 seconds at
  most by default. A change of rules waits for the calls inside each linked room too, unless the settings switch that
  off; one busy room makes it raise, and then no open room takes it (*recovered*, run).
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): to release every reference that it
  holds, and to end what it owns. **Used:** whoever opened the room calls it when the room is closed, and its world
  ends what is left open. A second cleanup does nothing. A room holds its rules and what it has handed out. It ends
  when it's closed or its world ends, and nothing that it handed out works after that (signed, #419). The rows are
  signed too:

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | Nexus | The root of the process | One for the process, with one lock | When that root ends. The rooms' gates drain first, and the logger goes last |
  | A room and its gate | Nexus | One for all its agents. The gate admits them | When the room is closed, or with Nexus |
  | The record of the worlds that Nexus made | Nexus | One for all, with its own lock | With Nexus, which only lets go of them |

- **How we'll know:** each kind of room tries what only a wider one may do. Bind and end spells after a link, hidden
  or not, beside describe-all calls. One check each for links, world modes, switching off, tokens, research, cleanup.
- **Known differences** (the finer ones under Details):
  - D52 isn't fully kept (#428; F29, F36, F41). The code that a room is given isn't yet cut to one spell (#419, #421).
  - The live room: calls that describe or filter every item raise for one that ends meanwhile (N22); a link, a refresh
    and a change of rules fail once a spell that a rule names has gone; a returned scope stays listed (N28). The
    viewer's record calls ask no rule, so a new spell shows there before a rule has judged it (#421).
  - A room reaches past its linked worlds (F29, F35, F43; room code: F15, F16), and a room built by hand needs no token
    and passes the creation switch (F28).
  - A handed-out conduit or resolution object works after its room ends, and a room doesn't end with its world (#312).
    A removal waits past its limit, and raises nothing, beside a run on the room's code engine (F19).
    `Nexus.cleanup` waits past its limit for a running command or script (N6). An `indexed` world outlives its rooms,
    against D79 (N9).
  - Rules: a room can stop later changes (F23), a public call drops a world's rules (F30), two changes can reopen a
    door while one applies (F31), rules are in no checkpoint (F32), an old room keeps old rules (F38, F46).
  - A read or a command beside a link can raise `AttributeError` or "already been cleaned", not an error to retry
    (N2, N23). D57, D64 and D62 are broken in places, and Nexus reads private data: under Details.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency`, the free-threading page (D59, D61, D63).
- **Details:** `663_whole_design/nexus_core.md`, "Details: AR Runtime Surface"; the canvases `nexus.md`,
  `nexus_core.md`,
  `nexus_rooms_and_commands.md` and `nexus_views.md` (signed 2026-12-31; outdated in places since #594).
- **Why:** `decisions/INDEX.md`, D2, D44, D51, D52, D57, D64, D79; #274, #428, #594, #615. Built 0.2.8367 to 0.2.8414.

### Component: Nexus Descriptor And ACL Managers

- **Signed off:** 2026-12-29, #423, the first two lines, with the plan of wave 5 of #497; 2026-12-30, imports, with
  the plan of their repair; the same day #419, the access rules of the Nexus patch, and #594, records. The rest isn't
  signed, unless a line says so.
- **Job:** Keeps a description of each world set up for rooms, and access rules for it and any world name asked for. It
  says what a room is shown, what its commands may use, what its code may do and whether a change is taken. The program
  writes the rules. It runs no command and writes nothing into a world itself (*recovered*, read).
- **Promises:**
  - A room reads the set of rules called "default" (D45), and a change of the rules takes hold at once, in every open
    room and in every new one (signed, #423).
  - A set of rules that somebody has registered under the name of the world is refused, until a Rift can choose its
    set (#427) (signed, #423).
  - A room reads one set of rules for each world: the one that its Rift has chosen, or "default" (D45). A change takes
    hold at once in every room that reads that set. When it names none, it changes "default" (signed, #419).
  - A rule laid over a profile only narrows it. The import roots that a user allows are exactly what room code may
    import; when none is left, nothing may be imported; a refused root stays refused (signed, 2026-12-30).
  - A policy does what its name says, in every call of the room: in the views, also over several worlds, in the
    commands, and in what gives out code. Otherwise, it isn't the user who decides (signed, from D51).
  - A rule above closes everything below it (D50). So a hidden world hides its conduits and its spells, and a denied
    member stands in no list, and no command reaches it (signed, #419). A lower rule can take away more. When it opens
    what a higher one has closed, it's refused, and the error names the contradiction (D50).
  - A rule that names one spell hides or closes that spell, and no other. A rule that allows by name opens only what it
    names (signed, #428). A rule that names one spell, when a second spell matches it later: it opens only the spell
    that it matched when it was set, and closes every spell that it matches (signed, #594).
  - What is hidden is out of reach. A hidden spell gives no description, no permissions, no members, no code and no
    live object (signed, #419).
  - A room can ask what is withheld from it. It learns that something is there, by its name or its id, and never what's
    inside: no description, no permissions, no members (signed, #419).
  - Source code has a policy of its own, and a room gets it until the user turns it off (signed, #419). So hiding the
    class of a spell, or one of its members, doesn't touch the code, and the texts of these policies say so. The first
    lines of a class and the path of its file count as code, and so does the text of its methods.
  - A room gets the code of the spell that it asked for. The whole file is only for a room from which nothing is
    hidden, because a hidden spell can stand in the same file. A spell of a world that the room isn't linked to counts
    as hidden from it (signed, #419).
  - A member that's denied for commands in one linked world is denied for every object in the room (signed, #419).
  - The ready-made command profile `safe` does what it says: under it, no command writes an object's attribute or
    reaches a dunder member (the owner, 2026-12-30, #419). Method calls stay allowed, because a static room uses the
    objects that exist already (D52, check 16), and the profile says so.
  - A conduit that a capability room hands out is a live door: what's melded through it isn't bound by the room's rules
    (signed, #419).
  - A codegen profile limits the Python that room code may run. What it says about conduits and spells doesn't bind
    that code yet (D31, #338).
- **What people see:**
  - A read leaves out what is hidden, and doesn't say so. Whoever wants to know asks what is missing. A call for code
    that is withheld says that it's withheld (signed, #419).
  - Setting a policy takes one call. When it can't take hold, the call raises, and says what to do (signed, #419).
- **Always holds:**
  - One place decides what a room may see, and every call goes through it (signed, #419).
  - A published record keeps its values after cleanup, an exception to the cleanup rule, so a read that races a removal
    finishes without taking a record lock (signed, #594).
- **Used by, and uses:** Used by AR Runtime Surface, by the program, which writes and reads the rules through Nexus,
  and by Spellbook and Conduit, which publish through Nexus. Uses the Aether and the live world, which it reads when
  they report and holds until it ends; tells Nexus when rules change. The rest is forbidden (*recovered*, read).
- **Threads** (D62, D63): one store of descriptions and one of rules, each for all threads with its own lock. A world
  has one draft at a time; compiled rules are read without a lock, and replaced, never edited. Not promised: that two
  threads may write one draft (*recovered*, read).
- **Cleanup** (D57, D64): Nexus ends both stores with itself, and a second cleanup does nothing; a world's records and
  rules are ended at its end too (*recovered*, read). The row is signed (#419):

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | The access rules, and the descriptions of worlds | Nexus | One for all, each with its own lock | With Nexus |

- **How we'll know:** change rules with a room open; imports by their checks; ask every view and command what each
  policy closes; open a spell of a hidden world; hide a spell before it is bound, and one that ends, then link.
- **Known differences** (the finer ones under Details):
  - Takes hold at once: not from inside a room (#284), not while a rule doesn't fit or Nexus is off (F46), and not
    for a room that stops it (F23), a kept function (F33) or a held helper (F38). A set can't be chosen (#427).
  - Only narrows it: an allowed builtin comes off every refused list (open question 1); room code imports what the rules
    don't allow (F15, F16, F22).
  - Policies, one place, out of reach: #419, #421, #425, #428; F37, F40, F41, F44. The record calls of the views and
    calls over several worlds ask no rule (#421), so a hidden spell's permissions come out there.
  - Closes what's below: a deny of a conduit or of the world's visibility closes no spell, and a contradiction is
    accepted (#425; canvas 31). That spell, and no other: #428, #590; F24; a rule matching two spells is refused.
  - Codegen profiles: F15 to F19, F22, F33. Also F25, F26, F27, F30, F32, F42, F43 and F51.
  - Not built (#419, #425): the source policy and its withheld answer, no live object of a hidden spell, a member
    denied in one world everywhere, the `safe` command profile's bar on attribute writes and dunder members. A change
    takes three calls; a rule that doesn't fit raises nothing while no room has its world linked, and its error says
    neither what to do nor whether the change was stored (N4, N12).
- **Made with:** as AR Runtime Surface (D59, D61, D63).
- **Details:** `663_whole_design/nexus_core.md`, "Details: Nexus Descriptor And ACL Managers"; the canvas
  `nexus_access_rules.md` (signed
  2026-12-31); for rules signed and not built, the patches `466_sort_the_design_docs` and `419_room_access_rules`.
- **Why:** `decisions/INDEX.md`, D31, D45 and its note, D50, D51; #419, #423, #428, #594. Built 0.2.8367 to 0.2.8414.

### Component: RiftSpace Workstation And Command Surface

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** What a caller can do in a room: the commands of its kind, the workstation where its agents keep things by
  name, events and records. It decides which commands each kind offers, which rule each asks and what research a room
  sees. It doesn't decide what rules say or which code passes, and keeps a result only when asked (*recovered*, read).
- **Promises:**
  - A static room uses the objects that exist already, and creates none; it can still change what is inside them. A
    capability room has what a static one has, and more; it runs no code. A codegen room is the most open one, and
    runs code (D52).
  - The codegen and the capability room have the `devops_` commands, and the static room doesn't. They serve only the
    conduits that the agent's Rift gives it (D27).
  - Every room lists, explains and runs its own commands by name: `describe_commands()`, `describe_command(name)` and
    `run_command(name, arguments)`, which runs only a listed command: a name off the list, or arguments that don't fit
    its signature, get a refusal that says what was wrong. `tool_definitions()` describes each listed command from its
    help (signed, #339).
  - A room is live, static rooms too: what is in a linked world shows in the room and can be used there, under its
    rules, with no refresh by anybody. What has gone leaves the room, and no call fails because it went (signed, #428;
    built in Melder 0.2.8396).
  - Agents in one room share its workstation, with its names and its one target. One can change what another has
    selected. Whether a target's own methods are safe from several threads is the target's business (signed, #274).
  - The workstation keeps and uses what was put there. Finding things in a world is the commands' work (signed, task
    add_workstation_to_rift_space, 2026-04-11). A static room holds weakly unless told otherwise, and the others
    strongly. A weak hold that can't be made raises (*recovered*, run).
  - Agents add code as modules that Melder builds, through a codegen room. Melder takes none of the user's own modules
    into its care, and replaces none (D42).
  - A module is checked before it's published (*recovered*, read). Its name is refused when it's loaded already, is
    Melder's, the standard library's or an installed package's, or lies outside what the rules allow. It gets the
    room's builtins (signed, 2026-10-25, epic codegen_room_policy_defects). When its code raises, nothing of it stays
    loaded (*recovered*, run).
- **What people see:**
  - A command that a rule refuses raises `ValueError`. The conduit lists and counts leave a closed conduit out
    (*recovered*, read).
  - A call on a room that is going or gone raises `RuntimeError`; while its gate is only closed, `tool_definitions()`,
    a refusal of `run_command` and adding a listener still answer. A `devops_` command in a static room raises
    `RuntimeError` too (*recovered*, run).
  - A removal waits for a running command (signed, #274). What a command did before it failed stays done
    (*recovered*, read).
  - In a static room, keeping a result that can't be held weakly, such as a text or `None`, raises after the method
    has run. A listener that raises also gives the caller its error after the work is done; as a check or a run
    starts it stops the request instead, and on `binding_collected` its error is dropped (*recovered*, run).
- **Always holds:** The help, `run_command` and the tool list cover the room's own list, and nothing else (signed,
  #339). The workstation's lock is never held while a target's code runs (signed, #274). A room's end ends no value
  that was only put on its workstation (*recovered*, run).
- **Used by, and uses:** Used by agents, tools, the program and room code (`command`, `workstation`). Uses the Rift,
  Aether, Conduit, Spellbook, DevOps Control Plane, MutationResearch, Crystallizer, engine (*recovered*, read).
- **Threads** (D62, D63): one command system and one workstation per room, for all its agents, each with its lock.
  Each command holds a gate ticket. All take turns on the command lock but the target and help commands, the checks of
  `devops_validate_pending` and a running script (*recovered*, read). That a target's code and a script don't run
  under the lock is signed (#274). `meld`, and a module's code while it's published, do (#323). A check or a publish
  that waits for a running script holds the lock, so the others wait behind it (*recovered*, run). Open on #344, #593.
- **Cleanup, one of its responsibilities** (D57, D64). The two rows are signed (#419):

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | A room's workstation: what agents have put there by name | The room | One for all its agents | With the room. It clears what it holds, and what it only points to weakly never kept anything alive |
  | A room's commands, memory, events, viewer and code runner | The room | One for all its agents | With the room |

  A second cleanup does nothing, and a later call raises. A published module stays loaded (*recovered*, run). Open on
  #344. The order is in Details.
- **How we'll know:** each kind's list is its own set, and the static one creates no conduit and runs no code. A name
  off the list runs nothing. A late bind needs no refresh. A selected target holds for its call. A removal waits. A
  refused or failed publish leaves nothing. Nothing the room held outlives it.
- **Known differences:**
  - Not every rule holds in every command yet (#419, #425, #428, #590), and hooks misfire with two agents (#285).
  - D52: the static room isn't fully kept (#428; F29, F36, F41). Its three `describe_spell_status_` commands are in no
    other room, although a capability room is to have what a static one has (N21).
  - D42: publishing replaces names of the program's own (F20), and a failed publish can remove another's parent (F21).
    After a save and a load, a published module gets all of Python's built-ins, not the room's (F5; D103).
  - A handed-out conduit or spell still works after the room ends, against the signed cleanup line (#312, #419).
  - "No call fails because it went": listings raise for an item that ends meanwhile (N22), and a returned scope still
    counts for `has_conduit_id` (N28). A link beside a command can make it raise "already been cleaned" (N2).
  - Room code reaches the engine past the command gate, hooks and records (F19), and can stop later rule changes (F23)
    or end the viewer (F39). A research write can change lanes that hold another world's work (F35).
  - `Nexus.cleanup` waits past its time limit for a command that holds the lock, against #274 (N6).
  - D57 and D64: event and memory records aren't ended, and an ended Aether stays held (N20, N33). It reads private
    data of the Aether, the worlds, conduits and the Rift (D59; no ticket).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** "Details: RiftSpace Workstation And Command Surface" in `663_whole_design/nexus_rooms.md`; every
  command of every room, in
  `canvases/nexus_commands.md`.
- **Why:** `decisions/INDEX.md`, D27, D42 and D52; #274, #339, #428 and #615; the canvases of rooms and commands (#450).

### Component: Codegen Internal Engine

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** Decides whether source may run under a world's codegen rules, what it is given when it runs and what comes
  back, runs it, and gives a publish its check and builtins. It doesn't publish (the room's command does). It must not
  decide a world's rules, but for a world with none, or write a memory record, and ends nothing that it borrows. It is
  no sandbox (*recovered*, read).
- **Promises:**
  - A codegen profile limits the Python that a room may run. What it says about conduits and spells doesn't hold for
    room code yet (D31, #338).
  - Code that a room made keeps that room's limits when a saved world is loaded: what the room took away is taken away
    again (D103). *Not built yet.*
  - Room code gets `viewer`, `workstation`, `target`, `command` and `codegen`, under `safe` too (signed, #337).
    `target` is the workstation's target as the run starts, or `None` when there is none (*recovered*, run).
  - The source is checked before anything is built or run, and refused code doesn't run (*recovered*, read).
  - The engine takes a world's codegen rules as they were compiled, and adds a few refusals of its own in every world
    (below). A world that the room holds no rules for runs under the `safe` rules (*recovered*, run).
  - Under `safe`, `hybrid` and `precision`, `open` is refused. `import` and `__import__` answer to one import rule,
    before the run and during it (signed, 2026-10-25, epic codegen_room_policy_defects). The program's own rules can
    allow `open` again under `hybrid`, also with the `precision` layer; `safe` refuses that (*recovered*, run).
  - What the code puts in `result` comes back, and what it prints, up to 65,536 characters unless the room sets
    another limit or turns this off. The program's own output isn't redirected (signed, #337).
  - Every run has an id. A failure in room code says the line, the run that the line is from, and its text. The room
    keeps the source of every run that passed the check until the room is removed (signed, #339).
  - Each run starts with fresh names. What a later run needs goes on the workstation (*recovered*, read).
  - Not promised: a time limit on a run or a way to stop one (#345), that threads the code starts end with the run,
    or protection against code that means harm (*recovered*, read; the threads run).
- **What people see:**
  - A refusal is an answer: not accepted, and why. It names the first fault only, and the answer of
    `validate_codegen` has no run id (*recovered*, run).
  - A failed run is an answer too, and what the code did before stays done. Only an `Exception` comes back in the
    answer; other errors reach the caller (*recovered*, read).
  - Some source raises instead of answering. `return` outside a function passes the check, and the run raises
    `SyntaxError`. An expression nested very deep (`RecursionError` or `MemoryError`) or a lone surrogate
    (`UnicodeEncodeError`) raises in a check too. So does a run whose error can't be turned into text (*recovered*,
    run).
  - Every profile refuses `async def`, `await`, `async for` and `async with` statements, `global` and `nonlocal`; an
    async generator expression passes. `safe`, `hybrid` and the `precision` layer also refuse `super().__init__()`
    and `type(x)` (*recovered*, run).
  - A published module is checked as if it ran in the room, but has only the builtins: `workstation` in it raises
    `NameError`, and its `print` goes to the program's output (*recovered*, run; read for the print).
- **Always holds:** Check, then build the names, then compile and run. The commands write the memory record of a run,
  never the engine (*recovered*, read).
- **Used by, and uses:** Used by the codegen room's code commands and, through `codegen`, by room code. Uses the Rift's
  codegen rules, the room's settings for `print`, its viewer, workstation, commands and events, and the `safe`
  profile's denied names (*recovered*, read).
- **Threads** (D62, D63): one engine for each codegen room, one object for all its agents. One lock is held for a whole
  request (#323), and the room's events are sent under it. Each request has its own context, names, printed text and
  result (*recovered*, read). The room's command lock isn't held while a script runs (signed, #274).
- **Cleanup, one of its responsibilities** (D57, D64):
  - It holds its checkers, the builder of a run's names, a compiler, a runner, a monitor and the kept sources. It
    borrows the Rift and the room.
  - The room ends it before the rest of the room, and it waits for a running script. It ends the monitor, empties the
    kept sources and lets the rest go. A second cleanup does nothing, and a later call raises (*recovered*, read).
  - Nothing ends the objects of a request; they go with the last reference. A function kept on the workstation keeps
    its run's names alive until it's let go (*recovered*, read). Threads that room code started go on (*recovered*,
    run).
- **How we'll know:** refused code builds and runs nothing. Each denied builtin and import is refused, before and
  during a run. The answer's keys and `reason` values for a good, refused and failed run, and the quoted line. The
  print limit. Each source that raises instead of answering. Runs take turns. Nothing that the engine held stays alive
  once the room ends.
- **Known differences:**
  - D31: room code imports any module (F15), gets out of the room's built-ins (F16), reads dunder attributes through
    `match` (F17), imports and takes over input through `help` (F18), and reaches the engine past the command gate
    (F19). An allow of `__import__` with imports off opens every import (F22).
  - D31: a run is judged only by the code rules of the world that it names (F56).
  - A rule change doesn't reach a function kept from an earlier run, and the ban on nested runs covers `codegen` only,
    not `command` (F33). `exit()` under `safe` closes the program's standard input and raises into it (F34).
  - D103 isn't built: after a save and a load, a published module gets all of Python's built-ins (F5).
  - A script and a waiting check can stop each other for good (#593; N1). `Nexus.cleanup` waits for a running script
    past its time limit, although it's meant to log that and go on (#274; N6).
  - Its cleanup ends only the monitor: its other parts, the objects of a request and the object that gives room code
    its nested runs are only let go (D57, D64; N20).
  - It reads a world's rules through a private call of the Rift, and writes the rules for a world with none a second
    time (D59, D61; no ticket).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** "Details: Codegen Internal Engine" in `663_whole_design/nexus_rooms.md`; the checks one by one, in
  `canvases/nexus_room_code.md`.
- **Why:** `decisions/INDEX.md`, D31 and D103; #337 and #339; the owner's decisions of 2026-10-25; the canvas of room
  code (#452).

### Component: Rift-Backed Frame Viewer Surface

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** The reading side of a room: `rift.space.frame_viewer`, `rift.get_frame_viewer()`, and `viewer` in room code.
  It reads what Nexus publishes about the linked worlds, and the room's rules, and gives links, summaries and
  descriptions, for one world or all. In a static room it also asks whether a spell has a live object. It doesn't
  decide what the rules say, and must not bind, build or change anything in a world (*recovered*, read).
- **Promises:**
  - One viewer for each room, for the room's whole life; it keeps no copy of a world (*recovered*, read).
  - A live room's lines in AR Runtime Surface hold for its reads (signed there, #428 and #594).
  - A call about one world names it with `frame_name`; there is no default world (*recovered*, run).
  - A spell is named by a source id, `book id:spell id`, and a room lists one version of each index, the active one
    (*recovered*, run). A listing's order is fixed: the world, conduits by id, spells by Book and spell id
    (*recovered*, read).
  - `list_spells`, `list_conduits` and the view helpers leave out, without a word, what the rules hide, and their
    descriptions give only the sections that the rules show. The viewer's name, id and record calls ask no rule.
    `describe_missing_surface` and `explain_target_access` say what is left out (*recovered*, run). Open on #421.
  - `count_spell_records` and `count_conduit_records` count what the room shows (signed, #594). The other calls over
    several worlds answer from what is published and ask no rule (*recovered*, run). Open on #421.
  - In its reads about one world, a static room's `list_spells` and view helpers show a spell only while the conduit
    that owns it holds a live object of it, never a `many`, one for each spellspace or a managed spell. Its record
    calls, descriptor topology and frame summary count or name the others (*recovered*, run). It asks whether an object
    exists and builds none (D52).
  - `get_view_frame`, `get_view_conduit`, `get_view_spell` and `get_view_multiframe` give a new helper each call. In a
    capability or codegen room a held one shows what came later. A static room's one-world helpers keep the spells
    that were live when they were made, so a caller that wants today's answer takes a new one (*recovered*, run).
  - The spell helper gives research and source of a shown spell in every kind of room. With research off it says so
    (*recovered*, run), and it never starts research (*recovered*, read).
  - Not promised: how long a read takes, one moment across calls or across the parts of one answer, or that every
    value is a plain copy (*recovered*, read).
- **What people see:**
  - A get or describe call gives the same "was not found" for a hidden thing and for one that isn't there. A wrong
    `frame_name`, and a world that the room isn't linked to, raise `ValueError`, each with its own text (*recovered*,
    run).
  - An ended room's reads raise `RuntimeError`, also through a held helper; while it's removed, new reads raise
    "RiftGate is closed." (*recovered*, run).
  - In a capability or codegen room a held one-world helper raises after a change of its world's rules, a refresh or
    a link of a world, and the caller takes a new one (*recovered*, run).
  - A read beside a link or a refresh can fail with an error that it can retry (signed, #274). Neither waits for the
    reads (*recovered*, read).
  - After a linked world ends, its listings raise `ValueError` about a missing frame description, its summaries give
    zeros, and its name stays listed (*recovered*, run). Open on #312.
- **Always holds:** every public read of the viewer and the helpers it makes holds the caller's ticket at the room's
  gate; a read inside another passes by re-entry (*recovered*, read). It runs the room's viewer hooks, but two reads at
  once can skip them (*recovered*, run). A removal waits for the reads inside and refuses new ones (signed, #274).
- **Used by, and uses:** Used by agents, tools, the program and room code. Uses the Rift (its view of each world and
  its gate), the room's hooks, what Nexus publishes, the room's compiled rules, the compiler's profile records, in a
  static room a conduit's live check, and MutationResearch, found through the Aether (*recovered*, read).
- **Threads** (D62, D63): one object for all threads, shared by the room's agents. A read runs on the caller's thread
  and starts none. A removal or a change of rules waits for the reads inside, and a new read waits while the change is
  applied (default settings); a link or a refresh doesn't wait (*recovered*, read).
- **Cleanup** (D57, D64):
  - The room ends the viewer, which lets go of the Rift and the room's hooks. A helper that a caller asks for is the
    caller's to end, as is a `clone()`, whose calls raise once the room has ended. A second cleanup does nothing, and a
    later call raises (*recovered*, run).
  - Nobody ends the helpers and links that the viewer makes for one call, the one-world helper under a conduit or spell
    helper, or a static room's filtered copy of the rules (*recovered*, read; views canvas 4 and 8).
- **How we'll know:** each listing after a late bind and an end; every public read beside a thread that binds and
  ends, and beside a link; a static room before and after a meld; each section hidden, and every call read; research
  on and off; every call after the room ends.
- **Known differences:**
  - "No call fails because it went" (signed, #594): the calls that describe or filter every item, and a detailed
    spell's profile read, can raise for one that ends meanwhile (N22, N34).
  - A read beside a link or a refresh can raise `AttributeError`, not the error to retry of #274 (N23).
  - A returned scope stays listed (N28), and so does a world that ended (#312). A held static helper doesn't show what
    came later (#428), and it, or an old room on a world made again, keeps the old rules (F38).
  - The record calls and calls over several worlds ask no rule (#421); peer ids, policy and the ids of hidden spells of
    a shown spell's index come out (#419); rules that hide a whole world or a member hide nothing (#425).
  - A hidden spell is reached and built through a shown one (F37); the program's own classes (F41), live objects (F51)
    and an existing object's `repr` (F40) come out; a handed-out object can be cleaned and break a spell (F42).
  - Research reads name unlinked worlds (F43), hidden conduits are named (F44), the viewer's description of itself
    carries a path of Melder's (F45), and a source view reads whatever file a module named (F48). Room code can end
    the viewer (F39).
  - Hooks are skipped when reads overlap (#285). In a static room, one broken spell that takes a spell-space object
    makes every one-world read raise until it's cleaned up (N24).
  - It reads private data of the Aether (D59), and the helpers, links and copies above aren't ended (D57; no ticket).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** "Details: Rift-Backed Frame Viewer Surface" in `663_whole_design/nexus_rooms.md`;
  `canvases/nexus_views.md`.
- **Why:** `decisions/INDEX.md`, D51, D52, D57 and D64; #274, #421, #425, #428 and #594.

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
- **Details:** "Details: Packaged Hardcopy Documents And Public Helper Exports" in `663_whole_design/foundations.md`.
- **Why:** not written down.

### Component: Packaged Agent Skill

- **Signed off:** Draft, not signed (D102).
- **Job:** Gives an agent that has only the installed package the pages on how to use Melder. It takes no part in
  binding, resolution or cleanup (*recovered*, read).
- **Promises:**
  - `melder.__skills__.path` is the skills folder inside the installed package, so the pages match the installed
    version (*recovered*, read).
  - It holds one skill, `melder`, in the open Agent Skills format: a first page, and pages by subsystem that an agent
    reads when it needs them (*recovered*, read; #662).
  - Each page is an ordinary file under that folder. Not promised: which pages there are (*recovered*, read).
  - Printing `melder.__skills__` shows the guide beside the folder, and where the folder is (*recovered*, read).
- **What people see:** Importing Melder reads no page. Printing raises `FileNotFoundError` when the guide is missing
  (*recovered*, read).
- **Always holds:** The wheel and the source package carry the guide, the first page and every other page
  (*recovered*, read). Only a change of the package writes them.
- **Used by, and uses:** Used by agents, tools and programs. It uses no other part of Melder (*recovered*, read).
- **Threads** (D62, D63): any thread; it holds only a path that never changes (*recovered*, read).
- **Cleanup** (D57, D64): it holds no resource, so there is nothing to end (*recovered*, read).
- **How we'll know:** its tests: printing and the path, a missing guide, each relative link of a page, the build
  taking every file, and each Python block of the pages running on its own (read; not run for this entry).
- **Known differences:** none found.
- **Made with:** `contracts/a_package_for_others` (D59).
- **Details:** the pages themselves.
- **Why:** #662.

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
- **Details:** "Details: Logging and Initialization Helpers" in `663_whole_design/foundations.md`.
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

### Component: Enum Names and Recorded Terminal Intent

- **Signed off:** Draft, not signed (D102).
- **Job:** Covered by the entry "String Enum Value and Persistence Compatibility", which is about both parts.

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
- **Details:** `src_architecture_design.md`, "Where Melder stores things", and "Details: Storage Folders" in
  `663_whole_design/foundations.md`.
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
- **Details:** "Details: Utilities" in `663_whole_design/foundations.md`.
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
