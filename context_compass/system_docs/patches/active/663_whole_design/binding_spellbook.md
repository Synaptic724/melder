# Binding and Spellbook: draft for the whole design (#663)

**Signed off:** Not yet. Lines marked with a decision or a ticket are signed already.

## For src_architecture_design.md

### Main parts

- **Binding Pipeline (Bind, Spell, SpellIndex)** makes a spell out of a class, a function or an object. It owns the
  spell's id, its address, how it was bound, and which version of an index is active. It publishes nothing. (signed,
  #441)
- **Spellbook Core (Binding and Conjure)** holds the spells of one part of a program. It opens the windows in which
  something is bound, conjures its one root, and ends its spells when that root ends. (signed, #440)
- **DI Descriptors and Contract Sockets** are what a constructor writes in a default to name a provider (`SpellMap`),
  or to leave a socket that a linked conduit may fill (`SpellContract`). They state a wish, and do nothing.
  (*recovered*, read)
- **Spellbook Configuration and System State** holds one Book's settings and hooks, and takes the kind of world
  (automatic or dynamic) and what it refuses to the world. (*recovered*, read)
- **Spell Examination Profiles** writes down what a bound thing is: its kind, its signature, its annotations. The
  compiler, the saved record and the rooms read it. It decides nothing. (*recovered*, read)

### Who may use what

- A program registers through a Spellbook: `bind`, `bind_inactive`, `scan` and `ensure_bound`. A conduit's calls go
  to its Book (*recovered*, read). Binding Pipeline publishes nothing: that is Spellbook's (signed, #441).
- Only Melder changes a SpellIndex; people change versions through a conduit (D55). Not built yet (#465).
- Spellbook Core may use Aether, AethericFrame, Binding Pipeline, SpellCompiler, Conduit, ConduitWard, Meld, DevOps
  Control Plane and Transaction Admission Plane. It tells Nexus, Crystallizer and MutationResearch. Aether only keeps
  the settings that a world shares, and calls nothing on a Book (signed, #440).
- The user writes the descriptors; SpellCompiler, Meld and ConduitWard read them. They call nothing
  (*recovered*, read).
- The user writes a Book's settings until they're final. Spellbook Core, SpellCompiler, Conduit, Meld, ConduitWard
  and Crystallizer read them (*recovered*, read).
- Binding Pipeline makes the profiles; SpellCompiler, Nexus and Crystallizer read them. A program sees one only on
  its spell (*recovered*, read).
- Melder's own classes can't be bound; a user's class that is built on one of them can (signed, #441).
- What isn't listed is forbidden.

### What holds everywhere

- A spell's id is the code of what is bound (D6), and one object registers once: in the process, or in each world
  (D7).
- One address has one active spell in its world (signed, #440). The address is the spellframe, or else the name of
  the class or function, plus the binding name (D84). Upper and lower case don't count (*recovered*, run).
- Every version of an index is bound the way its first one was, and an index always has an active one (D10, D56).
- The first conjure settles the kind of world (D3). Conjure refuses a broken graph (D5). After it, nothing changes
  in an automatic world (D4). In a dynamic one, a change that fails its check stays (D13, D14).

### Open questions: binding_spellbook

The questions under "Binding Pipeline" and "Spellbook" that are in the document stay. These are new.

1. **Spellbook: who ends a Book that never conjured, when its world ends?** A program binds `Needs` into a second
   Book of the world "jobs", and never conjures that Book. The world ends. The conjured Book ends with its root. The
   other one lives on, and `Needs` can't be bound in a new world: `SpellIdCollisionError` (run). *Proposed:* the end
   of a world ends its Books that never conjured, too (D57).
2. **Configuration: may two Books hold one configuration of the program's?** `Spellbook(aetheric_frame="two",
   configuration=cfg)` twice, and then `one.cleanup()`: the second Book's next bind raises "SpellbookConfiguration
   has already been cleaned" (run). *Proposed:* the second Book is refused when it's made, with an error that says
   why, as `upgrade_to_normal` already refuses the former Book's one.
3. **Descriptors: a payload on a shared provider.** `Special` asks for `SpellMap(Db, override={"url": "special"})`,
   `Db` is `unique`, and another class that takes `Db` was melded first. `Special` gets the `Db` with the default
   address, without a word (run). *Proposed:* keep it, and say in the design and the guide that a payload counts
   only when the provider is built for that consumer.
4. **Descriptors: may a cleanup empty what the caller handed over?** `held = {"url": "x"}`, then
   `SpellMap(Db, override=held).cleanup()`: `held` is `{}` afterward (run). *Proposed:* no. It only lets go of it
   (D64).
5. **Profiles: may people count on the `detailed` one?** `bind(..., profile="detailed")` keeps members, docstrings
   and source text on the spell until it ends. *Proposed:* the argument stays. The design promises the two names,
   and that a profile changes nothing about the spell, and not what the detailed one holds.

## For src_components_design.md

### Component: Binding Pipeline (Bind, Spell, SpellIndex)

- **Signed off:** 2026-12-28, #441, at c4f2f3554: this entry and its checks. Built in Melder 0.2.8363, but
  for the known differences.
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
  - A spell's address is its spellframe, or else the name of the class or function, plus its binding name. The
    module isn't part of it (D84). Upper and lower case don't count in an address (*recovered*, run).
  - A number, a text, bytes, a truth value or `None` is never bound, by `bind` or `bind_inactive` (signed, #472).
  - A bind loads no module that the program hasn't loaded (D80).
  - An installed package that can't be read stops no bind. A warning names it, and a class from it counts with an
    unknown version (D82).
  - A function cached with `functools.cache` or `lru_cache` is a spell of its own, and the functions that other
    standard wrappers keep count in the id (signed, #561).
  - A set that another thread changes while it's read doesn't fail the bind (signed, #562).
- **What people see:** A second bind of the same thing is refused, and the error names what is bound already.
  Disposal methods that a bind names are called, whatever was bound (D54). *Not kept today* for an object that
  exists already and for a function: nobody calls them there, and nothing says so (#460, canvas 2).
  A hook that fails stops with `HookExecutionError`, which carries the hook's own error (*recovered*, read). A second
  registration of one object raises `SpellIdCollisionError`, which carries the id (*recovered*, run).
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
  That ticket is #501.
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
  behind (signed, #500). The profile that a refused bind has made is still left to Python (*recovered*, run).
- **How we'll know:** its checks in `tests_components_design.md`.
  For the added lines: two addresses that differ only in case; a number bound; a broken installed package; the
  loaded modules before and after a bind; two cached functions; a bind beside a set that changes.
- **Known differences:** #460 (D54), #462, #465, and #525 for packages that are installed while the
  program runs. Without a ticket yet: canvas 9, the data inside an object (canvas 7), and
  `remove_from_spell_index` (D56).
  Also: a bind that one of its checks refuses never cleans up the profile that it made (D57; run). No ticket yet.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Nothing else is fixed for this part.
- **Details:** what each call does to a version and to its index is a table in the patch folder
  `441_binding_pipeline`, under "How it works" (not signed off).
- **Why:** `decisions/INDEX.md`, D6, D7, D8, D10 and D54 to D56. The runs stand on #409 and #410.
- **Still open:** see `src_architecture_design.md`, "Open questions: Binding Pipeline".
- **Parked by the owner** on 2026-09-19 (#214): a switch, so that the names in a Book's configuration count for an
  object that exists already, too.

### Component: Spellbook Core (Binding and Conjure)

- **Signed off:** 2026-12-28, #440, at b2b26cfc0: binding, conjure and late binds, cleanup, and lookups and
  settings. Built in Melder 0.2.8363, but for the known differences.
- **Job:** Holds the spells of one part of a program: the active ones, the parked ones, and those that it borrows.
  It opens and closes the windows in which something is bound, and conjures its one root conduit. When a conduit
  asks for it, it carries out a notch, a move between indexes and a cleanup. What a spell is, the Binding Pipeline
  decides, and whether it's right, SpellCompiler finds out.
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
  - A Book that never conjures has no root. Only the program ends it; the end of its world doesn't. Until then,
    its ids stay taken (*recovered*, run).
  - A conjure runs on worker threads of the Book, and ends them when it finishes, so a conjured Book holds none. A
    check after conjure, such as a meld that has to resolve or `validate_resolution()`, runs on the caller's thread
    (signed, #622).
  - While a late bind is being checked, a meld of that spell on another thread is refused at once, and the caller
    tries again (D19).
  - Cleaning up a spell while another conduit borrows it takes back every loan. A borrow that starts meanwhile
    treats the version as gone (signed, #627).
  - In an automatic world, `bind_inactive` is refused, also before the conjure (*recovered*, read). Where the
    world's settings refuse binding, `bind`, `scan` and `ensure_bound` are refused before anything changes
    (*recovered*, read).
  - A version that is bound as inactive through the Book reaches those who borrow its index, as one bound through a
    conduit does (signed, #572).
  - `bind` can block the new spell's whole index from lending, as it's bound (D91).
- **What people see:** A call that isn't allowed here is refused with its reason, before anything has changed
  (*recovered*). *Not kept today* by `configure_aether_frame` (canvas 3). How a lookup that finds nothing
  answers isn't settled: today four of the seven give back nothing, and three raise (canvas 6). When a Book
  takes over the settings that its world shares, it says so, and leaves alone what somebody else holds. *Not
  kept today* (canvas 2).
  A lookup by `spell_id` can give back nothing for a moment while a notch or a transfer of that spell is under way
  (*recovered*, read).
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
- **Threads** (D62, D63): any thread may use a Book, and it changes its own lists under its lock. A bind window
  belongs to the thread that opened it.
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

  Since 0.2.8417 the worker threads live for one conjure only (signed, #622). A Book that never conjured is ended
  only by the program (*recovered*, run). Two things that the program hands over are ended with the Book: a logger,
  and a configuration that the world doesn't share (*recovered*, run).
- **How we'll know:** its checks in `tests_components_design.md`.
  For the added lines: threads counted before and after a conjure; a meld beside a late bind; a cleanup beside a
  borrow; the refused calls of an automatic world; a blocked index that no link gets.
- **Known differences:** #294. Without a ticket yet: canvas 2, 3, 4, 7, 9 and 11, the Book's own bind
  hooks after conjure, and conjure hooks that run while the Book is locked. What a bind tells the others, and
  what happens when one of them fails, is open (#398).
  Also (D64): a Book ends the logger that the program handed to it, which it only borrows (run). And two Books that
  are handed one configuration both own it: the end of either ends it, and the other one then fails at its next
  bind (run). No ticket yet for either.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Nothing else is fixed for this part.
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D1, D3 to D7, D13 to D15, D33, D36 and D56. The other decisions stand with
  their day in the patch folder `440_spellbook`, under "How it works".
- **Still open:** see `src_architecture_design.md`, "Open questions: Spellbook".

### Component: DI Descriptors and Contract Sockets

- **Signed off:** Not yet. Lines with a decision or a ticket are signed already.
- **Job:** Lets a constructor say in a default what it wants, when the annotation isn't enough. `SpellMap` names a
  provider in this world. `SpellContract` leaves a socket that a linked conduit may fill. A descriptor only states
  the wish: it resolves, links and builds nothing (*recovered*, read).
- **Promises:**
  - `SpellMap(MyRepo)` takes `MyRepo` bound with no spellframe, under the default binding name, or under
    `binding_name`. What is bound under a spellframe is reached through the frame, never by its class (D8).
  - Several candidates for one place are an error. A `SpellMap` with nothing at its address waits as a missing
    input: the meld supplies the value, or raises and names what is missing (D9).
  - When the class that a `SpellMap` names is bound only at another address, conjure refuses it and names that
    address (D8).
  - A `SpellContract` without a provider is a missing input like any other: the `override` of a meld can hand the
    value over. Otherwise the meld raises before anything is built, and names the class, the parameter and the
    contract (D83). A borrower holds the provider that it's built with (D99).
  - A `SpellContract` takes its provider by name, a class and a Protocol alike (the owner, 2026-12-30, #577).
  - A `SpellContract` works in a dynamic world only. An automatic world refuses it at conjure (*recovered*, run).
  - A descriptor's `override` reaches the provider's constructor as the very objects that were given. The meld's
    own `override` wins over it, and it wins over the dependency (*recovered*, read).
  - The payload counts only when the provider is built for this consumer. A shared provider that exists already is
    handed over as it is, without a word (*recovered*, run).
  - A binding name is kept as written, and compared without regard to case (*recovered*, read).
  - A descriptor is never bound as a spell (*recovered*, run).
- **What people see:** `ValueError` when neither a class nor a spellframe is given, and `TypeError` for a binding
  name that isn't a text (*recovered*, run). The kind of the `override` isn't checked when it's made
  (*recovered*, run).
- **Always holds:** a descriptor says the same for as long as it's used. Nothing stops a change, and the next build
  reads what is there then (*recovered*, read).
- **Used by, and uses:** Written by the user. Read by SpellCompiler, Meld and ConduitWard. It uses Melder's rule for
  addresses, and nothing else. It calls nothing and registers nothing (*recovered*, read).
- **Threads:** one object for all threads, without a lock: made once, and only read afterward (*recovered*, read).
- **Cleanup:** the descriptor lives as long as the default that declares it, and Melder never ends one. It only
  borrows the class, the spellframe and the payload. A `cleanup()` lets go of them and can run twice; it also empties
  a list or dict that the caller handed over (*recovered*, run).
- **How we'll know:** the class lookup, by a bare and a framed binding; several candidates and none, by their errors;
  the contract without a provider, with and without `override`; the automatic world, by its refusal; the payload, by
  identity and by which one wins.
- **Known differences:** none for the signed lines.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D8, D9, D83 and D99; #577.

### Component: Spellbook Configuration and System State

- **Signed off:** Not yet. Lines with a decision or a ticket are signed already.
- **Job:** Holds what a program sets before its world runs: the settings of one Book (names of disposal methods,
  threads and time limit of the conjure, hooks), and the kind of world with what that world refuses. The kind and
  the refusals belong to the world; the Book only hands them over. It decides nothing about a spell (*recovered*,
  read).
- **Promises:**
  - Every Book has settings: those handed to it, those that its world shares, or fresh defaults. Settings made for
    another world are refused when the Book is made (*recovered*, read).
  - The defaults: no disposal names, five threads, 60 seconds for a phase, and the Book's disposal names after
    those of a bind (*recovered*, read).
  - The settings are final from the conjure on (signed, #440). Writing to them then raises (*recovered*, run).
  - The two disposal settings can be written only once, also before that, because a bind counts on them (signed,
    #440).
  - What counts for a whole world isn't in a Book's settings, but in the settings of the world (signed, #440).
  - The kind of world is automatic or dynamic. The first conjure settles it (D3).
  - In a dynamic world that is recorded, a Book's settings have to be final before its first bind (signed, #440).
    A conjure that is refused for this leaves the world as it was (*recovered*, read).
  - `configure_aether_frame` sets the world's settings before the world is settled, one after the other. A value
    that is refused leaves those before it in place (*recovered*, run).
  - A Book takes the bind hooks of its settings once, when it's made. `add_bind_hooks` and `clear_bind_hooks`
    change only that Book (*recovered*, read).
  - Other hooks have fixed names; an unknown name or something that can't be called is refused. A Book's list takes
    the place of the default list of the same name (*recovered*, read).
  - A world can share one configuration among its Books: the first one bound counts (*recovered*, read).
- **What people see:** `RuntimeError` when the settings are final, ended or written once already; `KeyError` for an
  unknown name; `ValueError` or `TypeError` for a wrong value (*recovered*, read). `add_disposal_methods` works only
  while no names are set, so after `with_defaults()` it raises (*recovered*, run). The switch `disposal` is kept, and
  nothing reads it (*recovered*, read).
- **Always holds:** a final configuration never changes (signed, #440). Hooks are only borrowed: the settings never
  run or end them (*recovered*, read).
- **Used by, and uses:** Used by Spellbook Core, SpellCompiler, Conduit, Meld, ConduitWard and Crystallizer, which
  records values and the names of hooks, never their code. Uses AethericFrame, which holds the settings of the
  world. What isn't listed is forbidden (*recovered*, read).
- **Threads:** one configuration for each Book, or one for a whole world. Its own lock guards every write; once
  final, it's only read (*recovered*, read).
- **Cleanup:** a Book ends a configuration of its own, and only lets go of one that its world shares (signed, #440).
  Ending it clears values and hooks, releases the callbacks without ending them, and can run twice; a call afterward
  raises (*recovered*, read). The settings of the world end with the world. The kind of world is a plain value.
- **How we'll know:** the defaults of a new Book; a write after conjure and a second write of a disposal setting, by
  their errors; bind hooks of one Book against another; a shared configuration that outlives one of its Books.
- **Known differences:** two Books that are handed one configuration end it for each other (D64; see Spellbook
  Core). `configure_aether_frame` changes the world and then raises (see Spellbook Core).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D3; the patch folder `440_spellbook`, under "How it works".

### Component: Spell Examination Profiles

- **Signed off:** Not yet. Lines with a decision or a ticket are signed already.
- **Job:** Looks at what is bound and writes down what it is: its kind (class, function or object), its signature
  and annotations, and what the spell made of it. The `detailed` profile adds members, docstrings and source text.
  It decides nothing: not the id, which reads the code itself, and not whether something may be bound
  (*recovered*, read).
- **Promises:**
  - Every spell has a profile, from its bind until it ends (*recovered*, read).
  - `bind(profile=...)` takes `general`, the default, or `detailed`. Another name is refused, and nothing is
    registered (*recovered*, run). A program can't add a kind of its own.
  - A profile changes neither the id nor how the spell is built (*recovered*, read).
  - A type that isn't there while the program runs, such as one imported only for the type checker, stops no bind:
    it's kept as its text. Annotations that can't be read at all count as none (*recovered*, read).
  - The text of a signature is the same in every process: it holds no memory address (*recovered*, read).
- **What people see:** `spell.profile`; `ValueError` for an unknown name (*recovered*, run).
- **Always holds:** a profile holds the bound object until its spell ends. What is published to a room's frame is a
  copy without live objects (*recovered*, read).
- **Used by, and uses:** Made by Binding Pipeline. Read by SpellCompiler (the constructor's signature), Nexus (the
  copy) and Crystallizer (which of the two kinds it was). It uses Python's own inspection. What isn't listed is
  forbidden (*recovered*, read).
- **Threads:** the binder makes a profile under its lock, and the binding thread completes it before the spell is
  published; afterward it's only read (*recovered*, read).
- **Cleanup:** the binder owns the examiner and ends it; no builder is ended by that. A spell owns its profile and
  ends it with itself, the inner parts first (*recovered*, read). Not kept today for the profile of a bind that a
  check refuses: only Python frees it (D57; run).
- **How we'll know:** both names and an unknown one; a bind of a class with a checker-only type; the same signature
  text in two processes; a spell's end, which ends its profile.
- **Known differences:** a refused bind doesn't clean up the profile that it made (D57). No ticket yet.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D6 and D57. The rest has no recorded reason.

## Evidence

Not for the design documents. Paths are under `src/melder/aether/` unless said otherwise. "probe N" is a script in the
architect's session scratch folder, `design/binding_spellbook/` (probe 1 is `probe.py`, probe 2 `probe2.py`, and so
on), run on commit fe92047fd (0.2.8431). Both sign-off boxes are ticked on #472, #500, #537, #538, #561, #562,
#572, #622 and #627. #577 was closed with the owner's decision written on it, and changed no code.

The two entries that were signed are copied line for line from the design document (checked by the script that wrote
this file). What was added to them is listed here, by entry.

**Binding Pipeline, added lines**
- Address and case: `src/melder/utilities/helpers/general_helpers.py:352-378` and 462-474; probe 6.
- Primitives refused: `spellbook/spellbook.py:9344-9383`; probe 1.
- D80, D82: `decisions/INDEX.md`; #537 and #538, both signed and read by the owner.
- Cached functions, changing set: #561 and #562 (signed and read); `spellbook/bind/spell_code_digest.py:70-92`.
- Hook error, collision error: `spellbook/bind/bind.py:457-463`; probe 1.
- Refused bind: `spellbook/bind/bind.py:919-969`; #500.
- Profile not cleaned: `spellbook/bind/bind.py:810-915` (made before the checks, no cleanup on a raise); probe 6
  showed one profile made and none cleaned for a function bound as `many`.

**Spellbook Core, added lines**
- Unconjured Book: `aetheric_frame/aetheric_frame.py:255-292` and `364-389` (only conduits are ended); probe 2.
- Threads of a conjure: `spellbook/spellbook.py:10766-10774`, `11361-11383`; probe 2 (no thread left); #622.
- Late bind and meld: D19. Cleanup beside a borrow: #627, commit b73e1b623.
- `bind_inactive` and refused binding: `spellbook/spellbook.py:8292-8299`, `4420-4442`; probe 1 (bind, scan).
- Borrowers of a parked version: `spellbook/spellbook.py:8465-8488`. Blocked index: `spellbook/spellbook.py:8884-8886`.
- Lookup during a notch or transfer: `context_compass/system_docs/src_components.md:1336-1344`.
- Caller's logger: `spellbook/spellbook.py:1001-1005`, `src/melder/utilities/logger/safe_logger.py:143-167`; probe 3.
- One configuration, two Books: `spellbook/spellbook.py:579-588`; probe 5. `upgrade_to_normal` refuses the former
  Book's one: `conduit/conduit.py:2751-2762`.

**DI Descriptors and Contract Sockets**
- `conduit/meld/contracts/spell_map.py:221-266`, `spell_contract.py:190-236` (the `clear()` of the payload).
- Precedence and identity: docstrings there (`override > contract > dependency`); probe 4 ran identity, a meld's
  `override` of the whole parameter, both missing inputs, the override of a contract and `HIDDEN_PROVIDER`.
- Automatic world: probe 4 (`CONTRACT_IN_AUTOMATIC_MODE`). Shared provider: probe 7. Caller's containers: probe 1.
- Errors and not bindable: probe 1.

**Spellbook Configuration and System State**
- Selection and defaults: `spellbook/spellbook.py:9433-9485`; `spellbook/configuration/spellbook_configuration.py`
  159, 271-307, 646-673.
- `add_disposal_methods`: same file 1425-1456; probe 1. `disposal` unread: searched `src/melder` for a reader.
- Hooks: same file 787-805, 931-961, 1062-1071; probe 1 (write and hook after conjure refused).
- `configure_aether_frame`: `spellbook/spellbook.py:10295-10351`; probe 1 (world dynamic after the refusal).
- Shared one: `spellbook/spellbook.py:9877-9937`. World's settings end: `aetheric_frame/aetheric_frame.py:289-292`.

**Spell Examination Profiles**
- `spellbook/spell_compiler/spell_examiner/spell_examiner.py:167-242`, `profiles/general_profile.py:166-189`,
  `strategies/binding_profile_strategy.py:106-114` and `149-192`; `spellbook/spell.py:763-767`.
- Readers: `nexus/frame_descriptor_manager.py:553-561`, `crystallizer/crystals/spell_crystal.py:397-401` (both
  under `src/melder/`). Names: probe 1.
