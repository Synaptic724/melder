<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: Binding Pipeline

- **Signed off:** By the owner on 2026-12-28, at commit c4f2f3554 (#441). It covers the entry and its checks. What
  stands under "What looks odd" or "Still to work out", or as open, isn't a part of it.
- **Worked in:** Nothing yet.
- **Comes from:** Its canvas is `canvases/binding_pipeline.md`, which the owner signed off on 2026-12-25, and again
  with its two corrections on 2026-12-28. The numbers below that begin with "canvas" are from there. A line with
  "the owner, 2026-12-25" was agreed while reading it.
- **Builds on:** Nothing.
- **What is built:** Most of it is there already. A line that the code doesn't keep today says so, with its ticket.

## The entry, for a part that has none

- **Job:** Makes a spell out of a class, a function or an object that exists already. It decides the spell's
  identity and address, keeps how it was bound, and holds which version of an index is active. It publishes nothing:
  that is Spellbook's.
- **What the id is for** (the owner, 2026-12-25): it's a fingerprint of what somebody registers. By it, Melder knows
  that this code is this code, doesn't register the same thing twice, and notices when a cached plan doesn't fit any
  more. It has to go deep enough to tell two things apart. With too little in it, a change isn't noticed. With too
  much, the cache is made anew all the time. In doubt, it's made anew. *Not kept today* for a cached plan whose
  constructor parameter means another class now (#464).
- **Promises:**
  - A spell's id is the code of what is bound: the names of its module and of itself, and its compiled code, with
    the code of its base classes. For an object that exists already, it's the code of its class and its data at the
    moment of the bind (D6, *published*). How something is bound isn't part of it (D6). Neither are line numbers,
    the order of the methods, and the imports at the top of the file (*recovered*).
  - The same code and the same data give the same id, whoever asks, from however deep in the program, and in every
    process with the same version of Python. Different data gives a different id. *Not kept today:* #411, for
    objects of Python's library and of installed packages, whose data isn't read (canvas 7), for such an object
    inside one of the program's own, which counts by its type alone, and for a `dict` inside an object, whose order
    counts (run by melder_design_eng on 2026-12-25, #441).
  - A package that is installed counts with its version (D6), and that is the version of exactly the package that
    the class comes from (the owner, 2026-12-25). *Not kept today* for packages that share the first part of their
    name (#463).
    - The same object registers once (D6). *Not kept today* when two objects get the same id: `ensure_bound` then
      gives back the first one's id, and binds nothing (#411, #462).
  - Two different objects that exist already can both be bound, each under a name of its own, also when they look
    alike (the owner, 2026-12-25). *Not kept today:* #462. How they're told apart isn't decided: parked by the owner
    on 2026-12-28 (#462).
  - Working an id out reads each thing that hangs on the object once, and remembers it until that bind is done. So
    the time goes by the number of things, and not by the number of ways to reach them (the owner, 2026-12-25). *Not
    kept today:* #409. While the id is worked out, the Book's bind lock is held, so the other binds of that Book
    wait (#409). What can't change, such as code, may be remembered over several binds, until the conjure. Then it's
    cleaned up, so that nothing stays behind (the owner, 2026-12-25). Data isn't remembered that long, because it
    can change in between.
  - What can't become a spell is refused at the bind, and nothing of it is left: a module, a Protocol as a provider,
    a class as a spellframe, an object or a function with another lifetime than `unique`, a lambda without a name, a
    class of Melder's own (*published*).
  - What is bound under a Protocol has all public members that the Protocol asks for, also those that it inherits
    from other Protocols (the owner, 2026-12-25). *Not built yet* for the inherited ones (#461). Today, only its own
    count (*published*).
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
- **What people see:** A second bind of the same thing is refused, and the error names what is bound already.
  Disposal methods that a bind names are called, whatever was bound (D54). *Not built yet* for an object that exists
  already and for a function (#460). Today, nobody calls them there, and nothing says so (canvas 2).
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
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): each thing releases every
  reference that it holds, and ends what it owns. **Used:** its one owner calls it, at the moment in the table. A
  second cleanup does nothing, and nothing uses the thing afterward.

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | The binder of a Book, which makes a spell out of what is bound | The Spellbook | One for all. One bind of a Book runs at a time | First thing when the Book ends. It lets go of the Book, its examiner, its id service and its hooks |
  | The id service, and what it remembers | The binder | One caller at a time, under the binder's lock. The call that only asks for an id makes its own | With the binder. *Not kept today:* what it remembers stays until the Book ends, and not until the conjure (#409) |
  | A spell | The Spellbook (D12) | One for all. Its lock guards later settings and its cleanup | When it's cleaned up (D15), or when its Book ends. It lets go of the class or object, which it never disposes, and of its hooks, its settings and what was built for it |
  | The index of a spell | The Spellbook | One for all. It has its own lock. Which version is active is read without it | When its last version goes, or when its Book ends. It lets go of its list of versions. Its id and its address, which are plain text, stay |
  | A scan | The call that runs it | One thread. Each call makes its own | When the call returns. Its cleanup runs when the scan ends, also when it fails (#489) |
  | Which installed package a module comes from (#486) | The Aether | One for all; kept for each module | With the Aether. Books only borrow it. Not built yet (melder_architect, 2026-12-29) |

  What a refused bind had made, it releases itself, before the error reaches the caller (the owner, 2026-12-28).
  *Not kept today* when one of the first checks refuses: the version list that was just made is never cleaned up,
  and only Python frees it. Nothing of it stays in the Book (#441, read and not run). What the id work remembers for
  one bind ends with that bind (the owner, 2026-12-28, #409). A borrower of a spell only lets go of it: that is
  ConduitWard's.
- **How we'll know:** "Its checks", below
- **State:** Built. Known differences: #409, #411, #462, #463, #465 and #471 (case 16). Without a ticket
  yet: canvas 9, the data inside an object (canvas 7), `remove_from_spell_index` (D56). Not built yet: D54
  (#460), the inherited members of a Protocol (#461), and a call that changes how something is bound (#241,
  parked).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Nothing else is fixed for this part.
- **Details:** What each call does to a version and to its index is a table under "How it works", "The life of a
  version and of its index".
- **Why:** `decisions/INDEX.md`, D6, D7, D8, D10 and D54 to D56. The runs stand on #409 and #410.
- **Still open:** 6 questions, at the end of `src_architecture_design.md`, under "Open questions: Binding Pipeline".
- **Parked by the owner** on 2026-09-19 (#214): a switch, so that the names in a Book's configuration count for an
  object that exists already, too.

## How it works

This is part of the design, and not a separate account of today (the owner, 2026-12-28): the part works like this,
and the design keeps it. Where this and a line of the entry above differ, the entry counts, because it names what
the code doesn't keep. The words come from the part's canvas, which the owner signed off on 2026-12-25, and
again on 2026-12-28 with its two corrections. What stands under
"What looks odd", or as still to work out, isn't agreed as meant. It stays here to be gone over later (the owner,
2026-12-28). A number in brackets, such as (7), is one of those points, as the canvas `canvases/binding_pipeline.md`
numbers them.

The *id* of a spell says what was bound. The *binding* says how: under which address, with which lifetime, and with
which settings.

### `Bind`

- **What it does:** Takes a class, a function or an object, and makes a spell of it. It refuses what can't be one,
  reads its constructor, works out its id, checks it against a Protocol, picks its disposal methods, and runs the
  hooks. It publishes nothing. That is done by Spellbook.
- **Why it's like that:**
  - *What can't work is refused at the bind,* next to the mistake: a module, a Protocol as a provider, an object
    with another lifetime than `unique`, a lambda without a name.
  - *A spellframe is a word or a Protocol, and never a class* (D8).
  - *Melder's own classes can't be bound,* each by its exact name. A user's class that is built on one of them can.
  - *Something can be registered without being resolvable,* such as a Protocol (2026-09-19, epic
    `discoverable_non_resolvable_registrations`).
  - *There are three hooks:* before, with the new spell, and after. An error in one of the first two stops the bind.
    They run without a lock, because a hook may bind something itself (the owner, 2026-09-21 and 2026-09-22, epic
    `bind_lifecycle_hooks_and_reference_strategies`).
  - *The settings of a managed spell belong to the binding,* and not to the id (the owner, 2026-10-17).
- **Who relies on it:** Spellbook, for every bind, and through it everybody who registers something. What it
  refuses, and why, is what people read first when they make a mistake.
- **What looks odd:**
  1. **A misspelled argument becomes metadata.** `bind` takes every name that it doesn't know as metadata for the
     spell. So `disposal_method_name=["close"]` goes through, and `close` never runs. That own names become metadata
     is the owner's decision of 2026-07-19, and the README says it. That a typing error disappears that way was
     noted on the same day (epic `object_contract_enrichment_program`). It stays like that, because `bind` can't
     tell the two apart (2026-12-25).
  2. **Disposal methods that are named in a bind only count for a class.** For an object that somebody has built
     already, and for what a function builds, `bind` takes the names, and nobody ever calls them. Nothing says so at
     the bind. Only the configuration guide mentions it. That the names should count for an object that exists
     already was accepted in September 2026, and put aside with the whole subject on 2026-09-19 (#214). On
     2026-12-25, the owner decided that they count, whatever was bound (D54). It isn't built yet (#460). *For an
     object, run by melder_0 on 2026-12-24 (#409). For a function, from reading.*
  3. **A Protocol that is built on another one is only checked in part.** Say that `Stream` is built on `Readable`,
     which asks for `read`. A class without `read` can be bound under `Stream`, because `bind` only looks at what
     `Stream` itself declares. It then fails at the first call of `read`, and not at the bind. Data without a value,
     such as `name: str`, isn't looked at either. On a class, that can't be seen, because it may only come with
     `__init__`. The README says that only the Protocol's own members count. On 2026-12-25, the owner decided that
     those it inherits count, too. It isn't built yet (#461). *From reading.*
  4. **`bind_inactive` skips the checks that `bind` makes on what is bound.** Without a spell, `Bind.bind` gives
     back a decorator. The public `bind` refuses a missing spell before that, and `bind_inactive` doesn't: it
     fails with an internal `AttributeError`, and leaves nothing behind. It also parks a number or a text as a
     version, which `bind` refuses. *Run by melder_design_eng on 2026-12-25 (#441, #472).* Corrected on that
     day: it said before that this way in can't be reached. *Repaired in 0.2.8355 (#472).*

### `SpellCodeDigest`

- **What it does:** Works out the id of what is bound. That is one hash. What goes into it depends on what it is:
  - *A class or a function:* the names of its module and of itself, and its compiled code. That is the body of every
    method, with its parameters, defaults, annotations and decorators, the values in the class, and the code of its
    base classes. The name of a local variable counts, too.
  - *An object that exists already:* the same as for its class, and the data of the object.
  - *Something from an installed package:* only its name and the version of the package. An object of such a class,
    or of one from Python's library, also counts with the text that it gives of itself. That holds when it is bound
    itself. Inside an object of the program, only its type counts, so two such parts with different data give the
    same id (run by melder_design_eng on 2026-12-25, #441).
  - *Never in it:* comments, docstrings, line numbers and the order of the methods. The imports at the top of a file
    aren't in it either, and neither is a function that the code only calls.
- **Why it's like that:**
  - *The id says what is bound, and never how* (the owner, 2026-10-18, D6). And only the code counts, without
    docstrings and comments (the owner, on the same day). So a corrected typing error in a docstring makes no new
    spell. Before, a changed method kept its id, and one class under two names was two spells.
  - *An installed package counts with its version,* and isn't read (the owner, 2026-10-18). Reading a large one took
    up to 3 milliseconds, and an upgrade would have changed the ids of the user's own classes.
  - *Two processes get the same id for the same thing.* So a recorded world can be compared with a running one. The
    version of Python counts, too, because the compiled code differs.
  - *It runs none of the user's code,* except the text that an object gives of itself.
  - *It only remembers what can't change:* the code that it has read, and the package that a module belongs to. Each
    Book has a memory of its own for that. Classes and objects can change, so they're read anew each time.
- **Who relies on it:** `Bind`. Then everything that uses an id: the registry of ids, the records, the cache of
  plans, and `check_if_bound` and `ensure_bound`.
- **What looks odd:** For most classes and functions of the program, nothing. Their id is their code, as it's meant
  to be. 5 to 7, 9 and 10 are about an object that exists already. It has no code of its own, so its data has to
  stand in for it. 10 is also about a class that changes while the program runs, and 8 is about installed packages.
  5. **Binding an object whose parts are shared can take very long** (#409). When several parts point to the same
     thing, that thing is read again for each way that leads to it. So the time doubles with each step: a chain of
     18 small objects took 2.9 seconds. All other binds of that Spellbook wait meanwhile. On 2026-12-25, the owner
     agreed that each thing is read once, and remembered until that bind is done. *Run by melder_0 on 2026-12-24.*
  6. **Data that is nested very deep doesn't count** (#411). Then only the class and the text of the object are
     left. So two objects that differ deep inside are taken for one. *Run by melder_0 on 2026-12-24.*
  7. **Two different library objects can be taken for the same one.** An example: somebody binds two `queue.Queue`
     objects, one as "jobs" and one as "mail". The second one is refused, because it's said to be registered
     already. For the program's own classes, the id reads the code and the data. For an object of Python's library,
     or of an installed package, it doesn't look inside. It takes the class, the version of the package, and the
     text that the object gives of itself, without its address. A queue only says `<queue.Queue object>`, and so
     does every other queue. For installed packages, the owner accepted the rule on 2026-10-18. The text was taken
     in on that day so that two clients with different settings aren't one spell. When the text says nothing, that
     doesn't help. A test calls it a known limit. On 2026-12-25, the owner decided that both can be bound. It isn't
     built yet (#462). *From reading, not run.*
  8. **For some packages, the version of another one counts.** An installed package is known by its version. But
     several packages can share the first part of their name, such as `google`. Then the version is taken from the
     one that comes first in the alphabet. So an upgrade of the package that is really used doesn't change the id,
     and one of the other does. The owner wants exactly the used one to count (2026-12-25). It isn't built yet
     (#463). *From reading, not run.*
  9. **The order in which an object got its attributes counts.** When one gets `x` and then `y`, and the other one
     `y` and then `x`, they have two ids for the same data. For the members of a class, the order doesn't count.
     *From reading.*
  10. **An object whose data has changed isn't known any more** (#409, D6). An example: a pool is bound, and then
      somebody takes a connection from it. From then on, `check_if_bound` says no, `ensure_bound` raises, and under
      another name the same pool becomes a second spell. The same goes for a class with a value that changes, such
      as a dict in which plugins register. A test shows that its id changes with it, and by reading, the calls then
      answer like for the pool. *Run by melder_0 on 2026-12-24.* The question to the owner stands there.

### `BindingManifest`

- **What it does:** Keeps how a spell was bound: its address, lifetime, disposal methods and settings. It has a hash
  of its own, the binding hash. When the same class is bound another way, its id stays the same, and this hash is
  another one. The manifest of one spell never changes.
- **Why it's like that:**
  - *The id only says what is bound.* So how it was bound needs a place of its own (the owner, 2026-10-18).
  - *Another binding means another plan.* An example: `Session` was `unique`, and is now bound with
    `unique_per_spell_space`. Then everything that is built on it has to be checked again, because a `unique` can't
    hold something that lives shorter than itself. So the cache of plans goes by the id and by this hash. Objects
    are stored under both, too, so that nobody gets one of the old binding.
  - *Permissions and hooks aren't in it,* because no plan reads them.
- **Who relies on it:** SpellCompiler, for its cache. Creations, for its stores. The Crystallizer records it, and
  says so when a rebuilt spell has another one. People read it as `spell.binding_manifest`.
- **What looks odd:**
  11. **There is no call that changes how something is bound.** Somebody has to clean the spell up, and bind the
      class again. That works. The cleanup marks everything that is built on it, and the next meld checks that
      again. In the example, a `unique` `Report` that takes the `Session` is refused then, and the error names both
      lifetimes. While other versions are parked beside it, the active one can't be cleaned up directly. Then
      somebody notches to another version first, cleans the old one up, stages it with the new lifetime, and notches
      back. A call that does that in one step was planned, and the owner parked it on 2026-10-19 (#241). *From
      reading.*

### `SpellIndex`

- **What it does:** Is the lasting place of a spell. It holds the ids of all its versions, and says which one is
  active. Its own id never changes.
- **Why it's like that:**
  - *Everything can hold on to the index, while the version behind it changes.* That is what makes a notch possible.
    It knows nothing about addresses, and tells nobody. Spellbook does that.
  - *Every version has the address of the first one,* so the same spellframe and the same binding name (the owner,
    2026-10-25, D10). The class can be a completely different one, and the lifetime and the settings aren't
    compared. After a notch, everybody who depends on the spell gets the other class. Without a spellframe, the name
    of the class is the address, so a renamed class is a new spell then.
  - *Cleaning up one version leaves the others.* When the root ends, all of them go, active or parked (the owner,
    2026-12-25).
  - *An index isn't a lineage.* It sorts versions, like an index in a database. A lineage is a root with its
    children (the owner, 2026-10-18).
- **Who relies on it:** Spellbook, ConduitWard, DevOps, MutationResearch and the Crystallizer hold it as a key.
  People get it from a spell, and give it to `notch_spell`, `bind_inactive` and an index link.
- **What looks odd:**
  12. **Three public methods change the index, and nothing else:** `update`, `add_member` and `remove_member`.
      `update` makes a version the active one, `add_member` adds one, and `remove_member` takes one out. Whoever
      calls one directly leaves the Spellbook with another truth. *Said by melder_0 on 2026-12-24 (#398).* On
      2026-12-25, the owner decided that only Melder changes an index (D55). It isn't built yet (#465). And four
      places write an address without asking whether it's the one of the index. Nobody has tried yet what that can
      do (#211, GAP-6).

### `Scan` and `ScanBindMetadata`

- **What they do:** The decorator `scan_bind` leaves a mark on a class or a function, with everything that a bind
  needs. `scan` then goes through one module, and binds what is marked there.
- **Why they're like that:**
  - *The mark registers nothing.* So importing a module changes nothing, and the program decides when it binds
    (README).
  - *One module, and nothing below it.* Otherwise, moving a file would change what is registered.
  - *Only what the module itself defines.* A marked class that is imported from elsewhere is refused, and an
    unmarked subclass of a marked one isn't bound.
  - *All checks are those of a bind,* so both ways have the same rules.
- **Who relies on them:** People who register whole modules, through `Spellbook.scan` and `Conduit.scan`.
- **What looks odd:**
  13. **A scan that fails halfway leaves what it has bound.** Its text says so. It's the same for any window with
      several binds. On 2026-12-25, the owner decided that it's meant that way: it raises, the program stops, and
      the user corrects it (D13). Whoever goes on in the same program, such as an agent, binds what failed and what
      is left by itself, and then runs `validate_resolution()`. A second scan is refused at the first class that is
      bound already. The text of `scan` says all of this. *From reading.*

### The life of a version and of its index

As it is today, from reading.

| Call | What happens to the version | What happens to the index |
| --- | --- | --- |
| `bind` | It's new, and active | A new one is made for it |
| `bind_inactive` | It's new, and parked | The one that is named gets one more version |
| `notch_spell` | The one that is named gets active, and the active one gets parked | It stays the same one |
| `cleanup_spell` | It's gone. The active one of several is refused | It ends with its last version |
| `add_to_spell_index` | A parked one moves over, and stays parked | The other one gets it. The old one ends when that was its last version |
| `remove_from_spell_index` | A parked one moves out, and stays parked. The only one is refused | A new one is made for it, without an active version |
| A transfer | The active one gets the new owner, and the parked ones go along | It goes along, with the same id |
| The end of the root | All of them are gone | All of them are gone |

- After the conjure, all of this only works in a dynamic world, except the end of the root.
- What a version has built stays in its scope, whatever happens to the version (D11).
- The two calls that move a version were made so that a spell can go from one index to another (the owner,
  2026-06-19). Since 2026-10-25, an index only takes versions with its own spellframe and binding name (D10). So no
  version can go to the index of another spell. What is left is taking one out, and putting it back. And since an
  index always has an active version (D56), taking one out can't stay as it is.

### What the owner added

While reading this canvas on 2026-12-25. None of it is built yet, unless it says so.

- **Disposal methods** that a bind names are called at the end, whatever was bound: a class, an object that exists
  already, or what a function returns (1 and 2, D54, #460).
- **A typing error in an argument** can't be known, because every unknown name is metadata. It stays like that (1).
- **A Protocol** counts with everything that it inherits from other Protocols (3, #461).
- **The id is a fingerprint** of what somebody registers. It says that this code is this code, and so the same thing
  isn't registered twice. How deep it goes is a balance. When it's too sensitive, the cache is made anew all the
  time. When it isn't sensitive enough, nobody knows that something has changed. In doubt, the cache is made anew,
  and that is fine (#464).
- **Comments and docstrings** should be in the id, too. On 2026-10-18, it was decided the other way. So this is
  open.
- **Each thing is read once** for an id, and remembered until the bind is done. What can't change, such as code, may
  be remembered from the first bind to the conjure. Then it's cleaned up, so that no data stays behind (5, #409).
- **Two different objects** can both be bound, also when they look alike (7, #462).
- **Of the installed packages,** exactly the one counts that is really used (8, #463).
- **Binding a class another way** takes a cleanup, a new bind and a new check. That is right, because another
  lifetime changes the whole plan: something that lives long can't hold something that lives shorter, such as a
  `unique` that takes something of a spell space (11). It works like that today.
- **A version can be a completely different class,** under the same name. Its binding should be about the same, and
  doesn't have to match exactly, because everything is compiled anew anyway. After the notch, everybody depends on
  the new one, and the other versions are still there. It works like that today.
- **Cleaning up a spell** takes one version, and never the others. The active one of several goes only after a notch
  to another one. One that is alone, or parked, can go. The end of the root conduit takes all of them. It works like
  that today.
- **An index always has an active spell,** and is never empty (D56). One call breaks that today:
  `remove_from_spell_index`.
- **Nobody but Melder changes an index.** It's a private matter, because a notch does all the work (12, D55, #465).
- **When something goes wrong during a bind,** also in a scan or in a window of several binds, it raises. The
  program should stop there, and the user corrects it. What was bound before stays (13, D13). It works like that
  today.

**Still to work out,** by the team, with a proposal for most of it at the end of
`../design/src_architecture_design.md`:

- **Objects that exist already: what do people and agents want to do with them?** That comes first. An example:
  somebody has ten objects, and wants to keep them and meld them. There should be a way for that. Whether the
  binding of such an object should be more flexible than that of a class isn't clear yet. What was thought about it
  before stands on the parked epic #214. These are parts of it:
  - Does Melder recognize what is bound by the thing itself, also when it has changed (10, #409)? The owner wants to
    know the price of both ways first.
  - May the name be a part of the id for them (7, #462)?
  - What does a meld give after a purge of such an object (2, #460)?
- Does somebody have to hand over the index to stage or notch a version, or does Melder find it by the name (12,
  #465)? The index is there in any case.
- Do comments and docstrings count?
- **The life cycle of a version and of its index, as a whole.** The table above is where it begins. What are
  `add_to_spell_index` and `remove_from_spell_index` for, now that a version can't go to another spell's index, and
  no index may be without an active spell?

## Its checks

For **"the same data gives the same id, and different data gives a different one"** (D6):

1. Two objects of one class, each at the head of a chain of 1,000 objects, that differ only in the last one. They
   get two ids, and both can be bound. *Today* the second bind is refused, from about 250 on.
2. The same object is asked for at the top of the program, and from 500 calls deep. The id is the same. *Today* it
   isn't, from about 150 objects on.
3. Two objects that know each other, `a` and `b`. The id of `a` is the same, however often it's asked for, and
   whether or not `b` was read before.

For **"each thing is read once"** (the owner, 2026-12-25):

4. The chain from #409, in which each node knows the next one twice, with 18 and with 36 nodes. The second takes
   about twice as long. *Today* each further node doubles the time.
5. Nine, and then 18 objects that all know each other. The number of things that are read grows with the references,
   and not without a bound.

For **"the same object registers once"** (D6), *open* for an object whose data has changed (#409):

6. Bind a pool, and change its data. `check_if_bound` says yes. `ensure_bound` gives its id, and binds nothing. A
   bind under another name, and one in another Book of the same world, is refused, and the error names the spell.
   *Today* the first says no, and the second raises. A bind under another name, also in another Book, makes a second
   spell. A bind in another Book under the same name is refused, because the world has that address already, and the
   error names the spell that holds it (run, #441).

What stands as *today* in 7, 8, 10 and 11 was run by melder_design_eng on 2026-12-25, and holds (#441).

For **"different data gives a different id"** (D6), and **"a package counts with its version"**:

7. Bind two different `queue.Queue` objects under two names. Both can be bound, and each name gives its own queue.
   The same queue under a second name is refused. *Today*, the second queue is refused, because the object is said
   to be registered already (#462).
8. A class comes from an installed package that shares the first part of its name with others. An upgrade of its own
   package changes the id, and an upgrade of one of the others doesn't. *Today*, it can be the other way around
   (#463).
9. Bind a class in two processes, and compare the ids. They're the same. Change a comment, and they stay the same.
   Change a method, and the id is another one. As today.

For **"an argument that `bind` doesn't know becomes metadata"** (*published*):

10. `bind(spell=Pool, existence="unique", disposal_method_name=["close"])`. It's bound, `disposal_method_name` is
    metadata of the spell, and `close` never runs. As today, because `bind` can't tell a typing error from metadata.

For **"what is bound under a Protocol has all public members that it asks for"** (the owner, 2026-12-25):

11. `Store` is built on `Closable`, which declares `close`. A class without `close` is bound under `Store`. It's
    refused, and the error names `close`. *Today*, it's bound (#461). The same goes for an object of that class, and
    for a version that is staged. A class that has `close` can be bound, as today.

For **"what can't become a spell is refused, and nothing of it is left"** (*published*):

12. A module, a Protocol, a class as the spellframe, an object with `many`, a lambda without a name, and a class of
    Melder's own. Each is refused with an error of its own. After that, the same address and the same class can be
    bound the right way. As today.

For **the hooks** (*published*):

13. A hook before the bind raises, and then one that gets the new spell. Both times, nothing is bound, and the same
    bind works without the hook. A hook after the bind raises. The spell is bound. As today.

For **"a scan binds what a module itself has marked"** (*published*):

14. A module has a marked class under two names, an unmarked subclass of it, and an object of it. One spell is
    bound. Then it also has a marked class that is imported from elsewhere. The scan is refused, and names it. As
    today.

For **"every version of an index has the spellframe and the binding name of its first one"** (D10):

15. Stage a version with another binding name, then one with another spellframe, and then a renamed class. All three
    are refused, and nothing has changed. Stage an edited class with the binding of the first. It works, and a notch
    to it doesn't move the address. Stage another class under the same spellframe and binding name, with another
    lifetime, and notch to it. Everybody who depends on the spell gets the other class. Clean up one parked version,
    and the others are still there. End the root, and all of them are gone. As today.

For **"what is built on a class is checked again when the class is bound another way"** (*recovered*):

16. `Report` is `unique` and takes a `Session`, which is `unique`, too. Meld it, clean `Session` up, and bind it
    with `unique_per_spell_space`. The next meld of `Report` is refused, and the error names both and their
    lifetimes. Bind `Session` as `unique` again, and `Report` can be melded. *Today*, its next meld still raises,
    and speaks of a spell space, until `validate_resolution()` has run, because the refused meld left a mark on
    `Report`. Without a refused meld in between, it melds at once (run, #441, #471).

For **"only Melder changes a SpellIndex"** (D55):

17. Take the index of a spell, and try to make another version active there, to add one, and to take one out. None
    of it is possible from outside. The index can still be read. *Today*, all three work, and the Spellbook then
    says something else than the index (#465).

For **"an index always has an active version"** (D56):

18. An index has one active and two parked versions. Clean up the active one. It's refused, and the error says to
    notch to another one first. Notch, and clean it up. It works, and the other two are still there. Clean up the
    parked one, and then the last one. The index is gone. As today. Move a parked version out with
    `remove_from_spell_index`. *Today*, it's in an index of its own, which names it as active, while the Book has no
    active spell for that index (run, #441). What has to come out is still open.

For **"when something goes wrong in the middle of a scan, it raises, and what was bound stays"** (D13):

19. A module has marked A, B and C, and B can't be bound. The scan raises, and names B. A is bound, and C isn't. As
    today when B is a name that the module imports. When B is a marked function that is bound as `many`, or a marked
    lambda, the error names nothing (run, #441).

For **"two threads that bind the same thing get one spell"** (the owner, 2026-12-28):

20. Eight threads bind eight different classes of one Book at the same moment, 100 times. All eight are bound each
    time. Not run.
21. Eight threads bind the same class at the same moment. One gets the spell, seven are refused, and the Book has
    one spell. Not run.

For **"everything releases its references"** (D64):

22. Bind an object, keep only a weak reference to it, and clean the spell up. The weak reference is dead: nothing in
    Melder holds the object any more. The same at the end of the Book, without the cleanup. Not run.
23. Bind a class that is refused, and keep only a weak reference to it. It's dead after the error. Not run.
