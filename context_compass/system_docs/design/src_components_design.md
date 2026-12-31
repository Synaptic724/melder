<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# src_components_design.md: one entry for each part

It only says what the owner has signed off, and what is built. An entry that is signed as a whole stands here
whole. Of a part whose draft is only signed in places, the signed lines stand here.

Every part has a design patch in `system_docs/patches/active/`, in the folder with the number of its story, for
what isn't signed or isn't built. SpellCompiler and Nexus have no canvas yet, so they are in
`466_sort_the_design_docs`. The questions that are still open stand at the end of
`src_architecture_design.md`.

## C3 Components Catalog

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
- **How we'll know:** its checks in `tests_components_design.md`.
- **Known differences:** #460 (D54), #462, #465, and #525 for packages that are installed while the
  program runs. Without a ticket yet: canvas 9, the data inside an object (canvas 7), and
  `remove_from_spell_index` (D56).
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
- **How we'll know:** its checks in `tests_components_design.md`.
- **Known differences:** #294. Without a ticket yet: canvas 2, 3, 4, 7, 9 and 11, the Book's own bind
  hooks after conjure, and conjure hooks that run while the Book is locked. What a bind tells the others, and
  what happens when one of them fails, is open (#398).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Nothing else is fixed for this part.
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D1, D3 to D7, D13 to D15, D33, D36 and D56. The other decisions stand with
  their day in the patch folder `440_spellbook`, under "How it works".
- **Still open:** see `src_architecture_design.md`, "Open questions: Spellbook".

### Component: SpellCompiler and Validation Pipeline

- **Signed off:** 2026-12-29, #464, 2026-12-30, #408, and 2026-12-31, #529 and #387, the lines below. The rest of the entry is a draft in
  `system_docs/patches/active/466_sort_the_design_docs/`, and isn't signed off yet.
- **Promises:** a plan from an earlier run is used only while the code and the binding of every spell in the Book, the
  kind of world, and what each constructor parameter means are unchanged: what it asks for, what a `SpellMap` or a
  `SpellContract` names, and the plain values that its `override` hands over. Otherwise all plans of the Book are made
  anew. In doubt, plans are made anew.
  A class annotation takes the class that it names, or another version of the same index (D53). A `list[...]`, a
  Protocol, `meld(TheClass)`, `purge` and `has_live_creation` go by the same rule. An index remembers the classes
  that it has served, also after a version is cleaned up, and a saved world keeps them. A class is known by its
  module and qualified name, and one made inside a function by the class itself. A type that is imported only for
  the type checker goes by its name. Built in Melder 0.2.8384.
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
- **Known differences:** a lookup through a text spellframe, and `SpellContract(spellframe=...)`, still go by the
  name (#577).
- **Why:** the owner, 2026-12-25 (in doubt, plans are made anew), and #464. Built in Melder 0.2.8361. For the
  class rule: two classes of one name have nothing to do with each other, and the class object alone wouldn't do,
  because a new version is another one (D10, D14). #408.

### Component: ConduitWard and Contracts

- **Signed off:** 2026-12-29: D71, D72, D74 (#519) and the plan of wave 3 of #497. 2026-12-30: D86 (#552, with
  #557) and D88 (#558). 2026-12-31: D97 (#598), D98 (#588, #603) and D99 (#602). These are the lines below. The rest
  of the entry is a draft in
  `system_docs/patches/active/437_conduit_ward/`, and isn't signed off yet.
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
- **What people see:** a refused transfer raises before anything changes. For an object that is out, it says how many
  are out. For borrowers that the new owner can't lend to, it names each of them. A meld of a borrowed class is
  refused, naming the part, while the borrower doesn't hold one that it would be built with.
- **Known differences:** after a share-everything cluster's leave or deletion, and for a `SpellContract` parameter,
  what was built isn't handed out, against D98 (#604).
- **Why:** `decisions/INDEX.md`, D43, D48, D71, D72, D74, D86, D88, D97, D98 and D99, and the plan of wave 3 on
  #497. Built in Melder
  0.2.8360, and 0.2.8373 for the borrowers of a transfer, and 0.2.8380 for lookups by id. D97 is in 0.2.8400, D99 in
  0.2.8401.

### Component: Creations and SpellSpace

- **Signed off:** 2026-12-29, #459 and #476 (D43, D75), the lines below. The rest of the entry is a draft in
  `system_docs/patches/active/438_creations/`, and isn't signed off yet.
- **Promises:**
  - Whoever gets a managed object gives it back, once. Melder trusts that: it keeps no record of who holds one, so
    an object that is given back twice can be lent to two holders (D43).
  - An object that was built with an `override` doesn't count against the limit while it's out. Once it's back, the
    pool can lend out more than its limit one time. When those come back, the surplus is closed, and the limit holds
    again (D75).
- **Known differences:** none for these lines.
- **Why:** `decisions/INDEX.md`, D43 and D75. Built in Melder 0.2.8363.

### Component: Crystallizer

- **Signed off:** 2026-12-31, #616 and #625 (with #539), the lines below, approved with those plans. The rest of this
  part's design isn't written yet (#613).
- **Promises:**
  - Everything that Melder saves for a later load carries a manifest: the Python and Melder versions that made it, the
    record's format and the day.
  - A load or a graft of a save made under another Python series, such as 3.15 for a save from 3.14, is refused before
    anything is built, and the error names both. Any release of the same series loads. A save without a manifest loads
    as before, and the report says that it names no Python.
  - Saved source runs only when it matches the hash recorded with it; what doesn't match is left out and reported. A
    saved record is code, and has to be kept as safe as code.
  - A record holds no Nexus token, only that one was set. After a load the program supplies it again, and until then
    the requirement refuses every call.
  - A load that builds modules from kept source runs each one only when the program imports it.
  - Checking a saved record opens a file that the record names only under the program's `user_source_root_paths`, or
    the working directory when none is set. The roots are the running program's, never the record's. Any other path,
    a network share included, is reported and not opened, and counts as not checked.
  - A restore or a graft doesn't contact a network share outside those roots, and doesn't run the record's saved
    copy of a module recorded there. The report says so, and names the setting that allows it.
- **Known differences:** none for these lines.
- **Why:** #616, #625 and #539. Built in Melder 0.2.8410, 0.2.8413 (how a share root is spelled) and 0.2.8422.

### Component: MutationResearch

- **Signed off:** 2026-12-29, #402 (D78), the lines below, approved with the plan of wave 5 of #497. The rest of
  the entry isn't signed yet.
- **Promises:**
  - When research can't record a bind, a parked bind or a notch, the change is finished, and then the call
    raises: it says what is bound, that research has no record of it, why, and the way out. A window records
    every bind that research can record, and its error names each that it couldn't; a failed check of the window
    doesn't hide it.
  - A call that would make research fail, such as staging a parent that isn't declared, or joining the lane
    "default", is refused.
  - It holds for research alone. What the Crystallizer and Nexus do when they can't hear of a change is open.
- **Known differences:** none for these lines.
- **Why:** `decisions/INDEX.md`, D78. Built in Melder 0.2.8367.

### Component: AR Runtime Surface (Nexus, Rift, RiftSpace)

- **Signed off:** 2026-12-29, #495 (D79), the line on cleanup, approved with the plan of wave 5 of #497;
  2026-12-30, #428 and #615, the line on research; 2026-12-30, the line on tokens, approved with the plan of its
  repair. The rest of the entry isn't signed yet.
- **Promises:**
  - `rift.cleanup()` does all that `remove_rift` does: it waits for the threads that are inside, up to the
    configured time, and raises when they stay. A world that Nexus made for its rooms ends with its last room. A
    direct cleanup isn't refused.
  - A room's research answers only for versions that a world the room is linked to holds, active or parked. Naming
    another one is refused, and no list gives out its id.
  - When a room token is required and none is set, every call that needs it is refused, and the error says how to set
    one.
- **Known differences:** the code that a room is given isn't yet cut to the one spell (#419, #421).
- **Why:** `decisions/INDEX.md`, D79; #615. Built in Melder 0.2.8367, 0.2.8410 and 0.2.8414.

### Component: Nexus Descriptor And ACL Managers

- **Signed off:** 2026-12-29, #423, the first two lines, approved with the plan of wave 5 of #497; 2026-12-30, the
  line on imports, approved with the plan of its repair. The rest is a draft in
  `system_docs/patches/active/466_sort_the_design_docs/`, and isn't signed off yet.
- **Promises:**
  - A room reads the set of rules called "default" (D45), and a change of the rules takes hold at once, in every
    open room and in every new one.
  - A set of rules that somebody has registered under the name of the world is refused, until a Rift can choose
    its set (#427).
  - A rule laid over a profile only narrows it. The import roots that a user allows are exactly what room code may
    import; when none is left, nothing may be imported; a refused root stays refused.
- **Known differences:** none for these lines.
- **Why:** `decisions/INDEX.md`, D45 and its note of 2026-12-29. Built in Melder 0.2.8367 and 0.2.8414.

### Component: ConduitCluster Auto-Sharing

- **Signed off:** 2026-12-29, #494 (D79), the lines on ending a cluster, approved with the plan of wave 5 of
  #497. 2026-12-30, #527 (D85), the line on what goes back, and #559 (D87), the line on a transfer, and #549 (D89),
  the line on a deletion. 2026-12-31, #598: the lines on several clusters and on links (D97, D98),
  and #599, the lines on how a cluster shares (D100). The rest is a
  draft in `system_docs/patches/active/436_conduit/`, and isn't signed off yet.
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
    logged.
  - `cluster.cleanup()` does all that `delete_cluster` does. A call that is refused changes nothing.
  - Only one thread ends a cluster: another cleanup or delete returns meanwhile.
- **Known differences:** a share-everything cluster's leave or deletion lets go of the conduit's own objects that were
  built on what it lent, against D98 (#604).
- **Why:** `decisions/INDEX.md`, D79, D85, D87, D89, D95, D96, D97, D98 and D100.
  Built in Melder 0.2.8367, 0.2.8372, 0.2.8375, 0.2.8380, 0.2.8400, 0.2.8402, 0.2.8409 and 0.2.8415.

### Component: Aether Singleton (Global Runtime)

- **Signed off:** 2026-12-29, #492, the lines below, approved with the plan of wave 5 of #497. The rest of the
  entry isn't signed yet.
- **Promises:**
  - The two caches of compiled plans that the process shares are released at the end of the Aether, and so is
    the cache of names that holds classes of the program. A restart in the same process takes longer for it.
- **Known differences:** none for these lines.
- **Why:** `decisions/INDEX.md`, D64 and its note of 2026-12-29. Built in Melder 0.2.8367.
