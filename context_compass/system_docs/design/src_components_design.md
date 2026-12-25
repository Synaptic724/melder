<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# src_components_design.md: one entry for each part

Each entry says in its first line whether the owner has signed it off. A yes to the HLD signs off no entry. The
names are those of the context docs, so Ownership Transfer, a part of ConduitWard, and ConduitCluster Auto-Sharing,
a part of AethericFrame, stand at the end.

**What is settled stands in the entries. What still has to be worked out doesn't move in there.** It stands at the
end of this document, under "Open questions", sorted by part. That place stays, also for a single thing that the
owner still has up in the air (the owner, 2026-12-25).

A line with a D-number is one of the owner's decisions (`decisions/INDEX.md`). *Proposed* is the architect's.
*Recovered* means that the code does it today, and nobody has said yet that it was meant.

## C3 Components Catalog

### Component: SpellCompiler

- **Signed off:** Not yet. This is a draft.
- **Job:** Works out what a spell needs, checks the graph, and prepares how an object is built. It never builds one,
  and it doesn't decide who may meld.
- **Promises:**
  - A constructor gets what its annotations ask for, as `constructor_parameters.md` says (*recovered*).
  - A class annotation gets the class that it names, or another version of the same index. When only a different
    class of that name is bound, the meld raises, and says so (D53). *Not built yet:* #408.
  - An annotation means what it means where the constructor is written: in its class, and in that class's module.
    That holds for an inherited constructor and for `__new__`, too (*proposed*). *Not built yet:* #390.
  - What is unclear is refused, and the report names every candidate and the way out (D8, D9).
  - What is missing waits as an input, and the meld names it (D9).
- **What people see:** At conjure, a report that names the spell, the parameter and what to write, and there is no
  conduit (D5). At a late bind, the same report. The spell stays bound, and can be melded once the cause is gone
  (D13). When a name in an annotation can't be found, the report says which one (*proposed*, not built yet).
- **Always holds:**
  - What a constructor asks for is read once, at the bind, and stays (*recovered*).
  - The check of the whole system and the check of one spell can each run without the other (D36).
  - Replacing the plan of a spell holds that spell, and no other (D17, D18).
  - A plan that an older Melder cached is never used (D47).
  - A plan from an earlier run is only used when everything that it was made from is still the same: the code and
    the binding of all spells in the Book, and the class that each parameter of a constructor means (*proposed*).
    *Not kept today* for the last one (#464). In doubt, plans are made anew (the owner, 2026-12-25).
- **Used by, and uses:** Used by Spellbook, at conjure and at a late bind, by Meld for a check that is owed, and by
  DevOps Control Plane. Uses Binding Pipeline, for what was read at the bind, and DevOps Control Plane, where it
  records its result.
- **How we'll know:** `tests_components_design.md`, once it's written. Until then, the cases stand in
  `constructor_parameters.md`.
- **State:** Built. Known differences:
  - #390: an inherited constructor's names are looked up in the subclass. A class then can't be bound, or gets
    another object than it asked for.
  - #408: a class annotation is matched by the class's name alone. Another class of that name can arrive, and
    nothing raises.
  - #392: the check of a whole Book replaces every plan, also beside melds, and can freeze a spell.
  - It writes the finished plan into the creation context, which belongs to Meld.
- **Made with:** Plain. No pattern is fixed.
- **Details:** `constructor_parameters.md`
- **Why:** `decisions/INDEX.md`, D5, D8, D9, D13, D17, D18, D36, D47 and D53. The facts stand on #398, in melder_0's
  answer A.
- **Still open:** 3 questions, at the end of this document, under "Open questions: SpellCompiler".

### Component: Binding Pipeline

- **Signed off:** Not yet. This is a draft. Its canvas is `../canvases/binding_pipeline.md`, which the owner signed
  off on 2026-12-25. The numbers below that begin with "canvas" are from there. A line with "the owner, 2026-12-25"
  was agreed while reading it.
- **Job:** Makes a spell out of a class, a function or an object that exists already. It decides the spell's
  identity and address, keeps how it was bound, and holds which version of an index is active. It publishes nothing:
  that is Spellbook's.
- **What the id is for** (the owner, 2026-12-25): it's a fingerprint of what somebody registers. By it, Melder knows
  that this code is this code, doesn't register the same thing twice, and notices when a cached plan doesn't fit any
  more. It has to go deep enough to tell two things apart. With too little in it, a change isn't noticed. With too
  much, the cache is made anew all the time. In doubt, it's made anew.
- **Promises:**
  - A spell's id is the code of what is bound: the names of its module and of itself, and its compiled code, with
    the code of its base classes. For an object that exists already, it's the code of its class and its data at the
    moment of the bind (D6, *published*). How something is bound isn't part of it (D6). Neither are line numbers,
    the order of the methods, and the imports at the top of the file (*recovered*).
  - The same code and the same data give the same id, whoever asks, from however deep in the program, and in every
    process with the same version of Python. Different data gives a different id. *Not kept today:* #411, and for
    objects of Python's library and of installed packages, whose data isn't read (canvas 7).
  - A package that is installed counts with its version (D6), and that is the version of exactly the package that
    the class comes from (the owner, 2026-12-25). *Not kept today* for packages that share the first part of their
    name (#463).
  - The same object registers once (D6).
  - Two different objects that exist already can both be bound, each under a name of its own, also when they look
    alike (the owner, 2026-12-25). *Not kept today:* #462.
  - Working an id out reads each thing that hangs on the object once, and remembers it until that bind is done. So
    the time goes by the number of things, and not by the number of ways to reach them (the owner, 2026-12-25). *Not
    kept today:* #409. What can't change, such as code, may be remembered over several binds, until the conjure.
    Then it's cleaned up, so that nothing stays behind (the owner, 2026-12-25). Data isn't remembered that long,
    because it can change in between.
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
  - An index always has an active version (D56). *Not kept today* by `remove_from_spell_index`, which leaves the
    version that it moves out parked in an index of its own.
  - Only Melder changes what an index holds and which version is active, because the addresses have to change with
    it (D55). People go through a conduit. *Not kept today:* three public methods of the index change it alone
    (#465).
  - Only a parked version can be moved to another index (*recovered*). No meld builds a parked version, so a move
    needs no pause (*proposed*, #410). On 2026-07-12, a pause was planned for moves and transfers, too, so that they
    work like a notch. It was never switched on.
- **Used by, and uses:** Used by Spellbook, and by everything that holds a spell. Uses Spellbook, SpellCompiler,
  which reads what a constructor asks for, Meld, Creations and DevOps Control Plane.
- **How we'll know:** `tests_components_design.md`
- **State:** Built. Known differences: #409, #411, #462, #463 and #465. Without a ticket yet: canvas 9, and
  `remove_from_spell_index` (D56). Not built yet: D54 (#460), the inherited members of a Protocol (#461), and a call
  that changes how something is bound (#241, parked).
- **Made with:** Plain.
- **Details:** What each call does to a version and to its index is a table in the canvas, under "The life of a
  version and of its index".
- **Why:** `decisions/INDEX.md`, D6, D7, D8, D10 and D54 to D56. The runs stand on #409 and #410.
- **Still open:** 6 questions, at the end of this document, under "Open questions: Binding Pipeline".
- **Parked by the owner** on 2026-09-19 (#214): a switch, so that the names in a Book's configuration count for an
  object that exists already, too.

### Component: Spellbook

- **Signed off:** Not yet. This is a draft. Its canvas is `../canvases/spellbook.md`, and the numbers below that
  begin with "canvas" are from there.
- **Job:** Holds the spells of one part of a program: the active ones, the parked ones, and those that it borrows.
  It opens and closes the windows in which something is bound, and conjures its one root conduit. When a conduit
  asks for it, it carries out a notch, a move between indexes and a cleanup. What a spell is, the Binding Pipeline
  decides, and whether it's right, SpellCompiler finds out.
- **Promises:**
  - `bind` registers one thing at one address with one lifetime, and gives back its id (*published*). The same
    object registers once (D6). An address has one active spell in its world, and a second bind there is refused,
    and names it (the owner, 2026-06-20).
  - `ensure_bound` binds what isn't registered yet, in one step, and says which of the two it was (*published*).
    What is registered can also stand in another Book, or in another world.
  - `conjure` checks every spell once, and gives back the root (*published*). When a spell is broken, it raises the
    report, and there is no conduit (D5). The Book can conjure again once the cause is gone (*recovered*). *Not kept
    today* when it fails at its very end (canvas 4).
  - The first conjure settles which kind of world it is, and every later one inherits that (D3).
  - In an automatic world, nothing can be bound after the conjure (D4). In a dynamic one, a late bind is registered
    first, and checked in the same call. When it fails, it stays, broken, and the call raises (D13).
  - Several binds can go into one window, and get their check at its end. When something raises in the middle, what
    was bound stays, and gets no check (the owner, 2026-12-20).
  - `cleanup_spell` retires one version, and leaves the others (the owner, 2026-12-25). It does that only in a
    dynamic world, and only where something can be bound (D15). The active version of several is refused, because an
    index always has one (D56). The error says to notch to another one first (*published*). A version that is alone
    goes together with its index, and a parked one can always go.
  - A Book ends with its root, and all its spells end with it: the active ones, and every parked version (the owner,
    2026-12-25). It can't end before it (*proposed*). *Not kept today* (canvas 1).
- **What people see:** A call that isn't allowed here is refused with its reason, before anything has changed
  (*recovered*). *Not kept today* by `configure_aether_frame` (canvas 3). A lookup that finds nothing gives back
  nothing, and doesn't raise (*proposed*). *Not kept today* by three of them (canvas 6). When a Book takes over the
  settings that its world shares, it says so, and leaves alone what somebody else holds (*proposed*). *Not kept
  today* (canvas 2).
- **Always holds:**
  - The id, the address, the index and the mark for "active" never say different things about a spell (D1). *Not
    kept today* when somebody calls an index directly (canvas of the Binding Pipeline, 12).
  - No meld meets a parked version (the owner, 2026-06-20).
  - An id belongs to one Book, from its bind until that Book gives it up (D7).
  - The settings of a Book are final from its conjure on (*published*).
  - Each window checks exactly what it has bound itself (*recovered*).
  - A cache that can't be read or written stops nothing (the owner, 2026-10-24).
- **Used by, and uses:** Used by Aether, AethericFrame, Conduit, ConduitWard, Meld, Binding Pipeline, SpellCompiler,
  DevOps Control Plane, Crystallizer and Nexus. Uses Aether, AethericFrame, Binding Pipeline, SpellCompiler,
  Conduit, ConduitWard, Meld, DevOps Control Plane and Transaction Admission Plane. It tells Nexus, Crystallizer and
  MutationResearch. It writes into Meld, Conduit, ConduitWard and its spells ("Where the borders leak" in `hld.md`).
- **How we'll know:** `tests_components_design.md`
- **State:** Built. Known differences: #294, #391 and #402. Without a ticket yet: canvas 1 to 4, 6, 7, 9 and 11.
  What a bind tells the others, and what happens when one of them fails, is question 1 on #398.
- **Made with:** Plain.
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D3 to D7, D13 to D15, D33 and D36. The other decisions stand with their day in the
  canvas.
- **Still open:** 4 questions, at the end of this document, under "Open questions: Spellbook".

### Component: Conduit

- **Signed off:** Not yet. This is a draft. Its canvas is `../canvases/conduit.md`, and the numbers below that begin
  with "canvas" are from there.
- **Job:** Is the scope in which objects are resolved, and the public door to a conjured world. It opens child
  conduits and spell spaces, and ends them. It checks whether a call is allowed here at all, and passes it on to the
  part that does the work. The clusters have an entry of their own, "ConduitCluster Auto-Sharing", at the end of
  this document.
- **Promises:**
  - One Spellbook has one root, and a root has one Spellbook (*published*). A child shares the one of its root.
  - A child resolves everything that its root can. Only a root changes the structure: it binds, links, notches and
    hands over. Cleaning up a spell also works through a child (*recovered*).
  - When a scope ends, its children end first, then its spell spaces, and then its own objects. All of it ends, also
    when something fails, and the failures are raised together (*published*, the owner, 2026-09-27). `with` does the
    same as `cleanup()` (*published*).
  - Ending a root is final. A child goes back to a pool, and is used again (*recovered*). Whoever gets it next gets
    it empty, without the objects, the name and the hooks of the one before (*proposed*). *Not kept today* when
    something still works in it (canvas 1, and 4 of the canvas of Creations).
  - A child can have a name. It's unique in its world, and gone when the scope ends (*published*).
  - An upgrade makes a root of a child. Its id and its objects stay, and its new Spellbook is empty (*published*).
  - A spell space is a scope for one request. What was resolved for it ends with it (*published*). A spell space
    that has ended refuses every call (the owner, 2026-09-27).
- **What people see:** After its end, a scope refuses every call, and says so. *Not kept today* by a child in its
  pool (canvas 1). A call that needs a root, a dynamic world, or something that was switched off is refused with
  that reason, before anything has started. *Not kept today* for a notch and an index move on a child: the error is
  an internal one (canvas 7). A change that meets another one gets in after it, or is refused after a while, and the
  error names who holds the place (D23).
- **Always holds:**
  - A child never outlives its parent (*recovered*).
  - What was switched off for a world is off for every call (*published*). *Not kept today:* the switch that refuses
    every change after conjure lets a notch and an index move through (canvas 2).
  - A pause holds the whole lineage: the conduit, its children and their spell spaces (*proposed*). *Not kept
    today:* `disable_meld()` holds only the one conduit (canvas 3), and nothing holds a spell space (canvas 20). In
    an automatic world, there is no pause (D4), so `disable_meld()` raises there and says so (*proposed*). *Today*,
    it does nothing.
  - A change that was begun gets ended, whatever comes out of it (*proposed*). *Not kept today* for an interrupt
    (canvas 4).
  - Opening a scope waits for no other work (*proposed*, from D17). *Not kept today* during a scan (canvas 6).
  - Nothing gets added to a warm meld (D18).
- **Used by, and uses:** Used by everybody who uses Melder, and by Aether, AethericFrame, Spellbook, ConduitWard,
  Creations, Crystallizer and Nexus. Uses AethericFrame, Spellbook, Binding Pipeline, SpellCompiler, ConduitWard,
  Meld, Creations, DevOps Control Plane, Transaction Admission Plane, Crystallizer and Nexus. It writes into
  ConduitWard and Meld ("Where the borders leak" in `hld.md`).
- **How we'll know:** `tests_components_design.md`
- **State:** Built. Known differences, without a ticket yet: canvas 1 to 4, 6, 7, 9 and 20. What happens with a hook
  that fails is question 1 on #398 (canvas 8).
- **Made with:** Plain.
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D4, D17, D18, D21, D23 and D27. The other decisions stand with their tickets in the
  canvas.
- **Still open:** 4 questions, at the end of this document, under "Open questions: Conduit".

### Component: ConduitWard

- **Signed off:** Not yet. This is a draft. Its canvas is `../canvases/conduit_ward.md`, and the numbers below that
  begin with "canvas" are from there.
- **Job:** Says which conduit borrows which spell from which other one, and carries the links and the contracts. It
  also knows the parent and the children of its conduit. It builds no object, and it closes none itself. How a spell
  gets another owner stands in an entry of its own, "Ownership Transfer", at the end of this document.
- **Promises:**
  - Sharing is a pull: the borrower asks, and names the owner (*published*).
  - Two root conduits of the same dynamic world can link (*published*). Linking the same two once more changes
    nothing (*recovered*).
  - There are two ways to borrow, one version or a whole index. The second table below says how they differ (D33).
  - A policy says what a conduit takes part in. The first table below has all five.
  - With `create`, a borrower can build with the spell. With `read`, it can only use an object that is there already
    (*published*). *Not kept today:* `read` does the same as `create` (canvas 1).
  - After a failed link, pull, removal or sever, nothing has changed (*recovered*). *Not kept today* for a pull with
    dependencies, and for an index link (canvas 5 and 8).
  - Whoever asks about a version gets the answer for that version, also when it's parked (*proposed*). *Not kept
    today* (canvas 10).
- **What people see:** After a pull, a removal or a sever, the next meld of a class that takes what has changed
  builds a new object. It is refused when nothing provides it any more, and also while the version that was pulled
  is parked at its lender. A child conduit that has stored such an object goes on handing it out, also when what it
  was built on has been closed (D48). A link or a pull that a policy forbids is refused, and the error names the
  conduit and its policy.
- **Always holds:**
  - A link is there for both sides, or for neither (*recovered*).
  - Every borrower hears of a change at its lender, whoever links, unlinks or ends at that moment (*proposed*). *Not
    kept today* when a root ends (canvas 4).
  - A version that is cleaned up leaves every contract first (D15).
  - A pull, a removal and a sever drop the stored objects whose class takes what has changed. The end of a lender
    counts like a sever. They are taken out of the borrower's store, and aren't disposed. Whoever works in the world
    cleans them up (D48). Only the store of the borrower itself is touched. Its child conduits keep theirs (D48),
    and so do its spell spaces and its cluster (*recovered*). An index link does the same when it begins and when it
    ends (*proposed*). *Not kept today* (canvas 8).
  - They drop no other object than those (*proposed*). *Not kept today:* a sever, and the end of a lender, also drop
    an object whose class takes something through another link (#405). Taking back a parked version does the same
    (canvas 10).
  - A borrower never gets more than the spell's own permission, except under `whitelist_all` (*published*). `block`
    is nothing that somebody can ask for, so a pull that asks for it is refused (*proposed*). *Not kept today:*
    #422. An index link lends no version whose own permission is too small (*proposed*). While such a version is
    active, the borrower has nothing in its place, and the error says why. *Not kept today* (canvas 2).
  - When a conduit ends, letting go of its links takes nothing out of its store before it has been disposed (D11).
    *Not kept today:* #403.
  - A child conduit stands in its parent's list for as long as it's in use (*recovered*, #354). When a parent ends,
    all its children end, and all their failures are raised together (*published*). *Not kept today* by the call
    that ends only the children: their failures stand in the log (canvas 11).
- **Used by, and uses:** Used by Conduit, for every public call about links, contracts and children, and by
  Spellbook, Aether, Crystallizer and Nexus. Uses Spellbook, DevOps Control Plane, AethericFrame and Crystallizer.
  It writes the borrowed spells into the Spellbooks of both sides ("Where the borders leak" in `hld.md`). It may
  take an object out of Creations only for the lines above that say so.
- **How we'll know:** `tests_components_design.md`
- **State:** Built. Known differences: #403, #404, #405, #422 and #426. Without a ticket yet: canvas 1, 2, 4, 5, 8,
  10 and 11.
- **Made with:** Plain.
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D11, D15, D33 and D48. The runs stand on #399, in melder_0's comment of 2026-12-24.
- **Still open:** 3 questions, at the end of this document, under "Open questions: ConduitWard".

**The five link policies** (*published*, in the API reference and the lesson "Ward policies"):

| Policy | Starts a link | Is linked to | Borrows | Lends |
| --- | --- | --- | --- | --- |
| `default` | yes | yes | yes | by the spell's own permission |
| `whitelist_all` | yes | yes | yes | every spell, a blocked one as `create` |
| `block_all` | no | no | no | nothing |
| `inbound_only` | no | yes | yes | by the spell's own permission |
| `outbound_only` | yes | no | yes | by the spell's own permission |

- *Not kept today:* `block_all` only refuses to lend, and `whitelist_all` still refuses a blocked spell in the
  ordinary way (#422).
- `inbound_only` and `outbound_only` say who may start a link, and nothing about what flows afterward (*recovered*).
  With that reading, the reference, the lesson and the code agree. Read as limits on borrowing and lending, the
  reference contradicts itself: `outbound_only` would lend, and refuse everybody who asks. The texts have to say it
  plainly (#426).
- *Proposed*, where the texts are silent: a link with a `block_all` conduit is refused from both sides, because a
  link is one contract between the two. It joins no cluster. And a blocked spell counts as `create` under
  `whitelist_all`, because that is the widest mode.
- While there are contracts, `block_all` can't be set, because it would contradict what is lent (*published*).
  `whitelist_all` can't be set either (*recovered*). *Proposed:* it can, because it only opens more.

**The two ways to borrow** (D33; the rest is *recovered*):

| | A pull | An index link |
| --- | --- | --- |
| What is lent | One version | All versions of the index, also those that come later |
| The lender notches away | The borrower keeps its version. While it's parked, the borrower can't meld it | The borrower has the new version in the same step |
| The lender notches back | The borrower can meld it again | As with every notch |
| The permission | One for each version | One for the whole index |
| What the spell depends on | Comes along when the caller asks for it, from whoever owns it | Doesn't come along |
| Taking it back | Each version alone, or together with the spell that needed it | Only the whole index |

### Component: Meld

- **Signed off:** Not yet. This is a draft. Its canvas is `../canvases/meld.md`, and the numbers below that begin
  with "canvas" are from there.
- **Job:** Is the only way from a spell to a live object. It finds the spell that somebody asks for, decides whether
  it may run, runs a check that is owed, and builds the object or finds it. What a spell needs, and the code that
  builds it, come from SpellCompiler. Where an object is kept is up to Creations.
- **Promises:**
  - Somebody asks by name, by class, by address, or by the id of an index, and gets the version that is active now.
    An id is exactly one version, and only the active one gets built (*published*). What isn't registered isn't
    found (D9).
  - A class gets that class, or another version of it (D53). *Not built yet* (canvas 2, #408).
  - The object has the lifetime of its spell: the same one again, or a new one (*published*). When several threads
    ask for the first time at the same moment, one of them builds it, and all of them get that one (*recovered*).
  - `override` gives the constructor other arguments, for this one object or for something inside it (*published*).
    They stay with what they built. When the object is there already, the meld is refused, because it can't be built
    again (*recovered*).
  - A check that is owed runs before anything is built (*published*). Its result doesn't depend on who melds first
    (*proposed*). *Not kept today* for a borrowed spell (canvas 1).
  - What a constructor needs and nobody provides is said before anything is built (*published*).
  - Looking builds nothing: `has_live_creation` and `describe_live_creation_status` only say what is there
    (*published*). `meld_existing_spell` gives out what is there, or raises (the owner, 2026-04-12).
  - `purge` ends what the caller's own scope may end, and nothing else. The binding stays, and the next meld builds
    again (*published*, the owner, 2026-09-20).
  - Hooks run around the meld that somebody asked for: some before, some after, and one for each new object. When
    one of them fails, the meld fails (*recovered*).
- **What people see:**

| Case | What comes out |
| --- | --- |
| Nothing is registered under what was asked for | An error that names it. For a parked version, it also names its index and the way to go on |
| It's registered as a definition only | Refused. The value comes through `override` |
| Its check has failed | The report of the check. The first time, its first line names the incident (D25) |
| A parameter has no provider | Refused, and the error names the parameter, before anything is built |
| Another thread is binding it at this moment | Refused at once. Try again (D19) |
| It gets a new plan at this moment | The meld waits for that, and goes on |
| It's being handed over at this moment | Refused, and the error says so (*proposed*). *Today*, it looks like a broken spell (canvas 4) |
| It's made for a spell space, and is melded through a conduit | Refused, and the error says so. *Not kept today* in every case (canvas 13, #413) |
| A hook or a constructor fails | The meld raises, and names it |

- **Always holds:**
  - Nothing gets added between a meld and an object whose plan is ready (D18).
  - A meld waits for the spell that it needs, and for no change elsewhere (D17). *Not kept today* as far as speed
    goes: one owed check slows down the whole Book (canvas 6, #342).
  - As long as a meld uses a plan, nobody takes it away (the owner, 2026-09-26). *Not kept today* by a check of the
    whole Book, and by a transfer (canvas 16 and 18).
  - No meld waits without an end (D1). *Not kept today* (canvas 16, #392).
  - What Melder finds out about a spell comes from the Book that owns it, and is the same for everybody who shares
    it (*proposed*). *Not kept today* (canvas 1).
- **Used by, and uses:** Used by Conduit, which has the public calls, and by Spellbook, Binding Pipeline,
  SpellCompiler and ConduitWard. Uses Aether, AethericFrame, Spellbook, Binding Pipeline, SpellCompiler, Creations
  and DevOps Control Plane. It writes marks on a spell ("Where the borders leak" in `hld.md`).
- **How we'll know:** `tests_components_design.md`
- **State:** Built. Known differences: #392, #408, #410, #413. Without a ticket yet: canvas 1, 4, 5 and 8. The first
  of them matters most, because a borrower can break a spell of its lender without wanting to.
- **Made with:** Plain.
- **Details:** `constructor_parameters.md` has what counts as "that class".
- **Why:** `decisions/INDEX.md`, D9, D17 to D19, D25, D33 to D35 and D53. The other decisions stand with their day
  in the canvas.
- **Still open:** 5 questions, at the end of this document, under "Open questions: Meld".

### Component: Creations

- **Signed off:** Not yet. This is a draft. Its canvas is `../canvases/creations.md`, and the numbers below that
  begin with "canvas" are from there.
- **Job:** Keeps the live objects of a scope, and ends them with it. A scope is a conduit, a spell space or a
  cluster. The pools of the managed spells stand beside the objects of a root. It doesn't decide whether an object
  gets built, or in which scope it belongs.
- **Promises:**
  - When a scope ends, every object in its store gets its disposal methods, each once and in their order
    (*published*, D11). What its class takes, and from whom, makes no difference. The idle objects of a pool count,
    too. *Not kept today:* #403.
  - The newest object ends first, so nothing is closed before the objects that were built on it (*published*, the
    owner's decision of 2026-08-01). *Not kept today* in two cases (canvas 3).
  - When a disposal method fails, the others still run, and all the failures are raised together once the scope has
    ended (*published*, the owner's decision of 2026-09-27).
  - Disposal methods that a bind names are called, whatever was bound (D54). *Not built yet* for what a function
    returns and for an object that exists already (#460): today, they're only looked for on a class (*published*).
    Without names in the bind, the program ends those two itself. The names in a Book's configuration only count for
    a class (*published*).
  - An object stays with the scope that built it. Cleaning up its spell, binding the class again, and a notch end no
    object. A `many` object that was made for another one ends with its own scope, and not with that other one
    (D11).
  - A class that is bound again another way gets new objects. The old ones end with the disposal methods that they
    were bound with (the owner's decision of 2026-10-25).
  - A purge ends the objects of one spell at once, and the spell stays bound (*published*). Only the scope that owns
    them may do it: a conduit or a spell space for its own objects, the owner of the spell for a `unique`, the root
    of a lineage for the lineage, and the leader for a cluster (the owner's decision of 2026-09-20).
  - A scope that is used again starts empty (*proposed*). *Not kept today* when something is still being built in it
    at its end (canvas 4).
  - A pooled object is lent, and it's the holder who gives it back (D43). Its reset methods run at each return, and
    its disposal methods only when the pool lets go of it (*published*). `elastic` never refuses, `limited_quantity`
    does at its limit, and `queue` waits, but never longer than the time that was set (*published*).
- **What people see:** Nothing, when all goes well. Otherwise one ExceptionGroup with every failure, once the scope
  has ended. A purge says how many objects it has ended. When an object is finished after its store has ended for
  good, it's closed, and its meld raises. A pool that has nothing to lend raises `ManagedSpellExhaustedError`, and
  says what to do. A spell of a cluster can't be melded while the cluster has no leader, and the error says so. A
  `many` object without disposal methods isn't kept anywhere, so neither a purge nor a look at what is alive finds
  it (*published*).
- **Always holds:**
  - A `unique` of any kind has one object in its store at most, however many threads ask at the same moment.
  - Four things take an object out of a store: the end of its scope, a purge, a transfer (D16), and a contract
    change while the conduit goes on (D48). Nothing else does.
  - When the scope itself ends, no object leaves the store before its disposal methods have run. *Not kept today:*
    #403.
  - A transfer and a contract change treat every object alike, whatever its type is (*proposed*). *Not kept today*
    for a `dict` (canvas 1).
  - Building one object, or closing it, holds up no other one (D17).
  - With `limited_quantity` and `queue`, no more objects are alive than the limit allows. An object that was built
    with an `override` doesn't count (the owner's decision of 2026-10-16), and when somebody lowers the limit, those
    that are alive stay. Once such an object has come back, the limit counts again (*proposed*). *Not kept today*
    (canvas 10).
- **Used by, and uses:** Meld and what SpellCompiler generates find objects here, and put new ones in. They read the
  store directly, because that is the fastest way (D18). Conduit has a store for itself and one for each of its
  spell spaces, AethericFrame has one for each cluster, and they end them. Aether makes and ends the one way back
  into the pools. ConduitWard takes objects out, as its entry says. Uses Binding Pipeline, for the lifetime of a
  spell, its disposal methods and the settings of a pool, and Conduit, to know the root that somebody means.
- **How we'll know:** `tests_components_design.md`
- **State:** Built. Known differences: #403, #404, #458 (canvas 5) and #459 (canvas 10), and canvas 1 to 4, which
  have no ticket yet. Not built yet: D54 (#460).
- **Made with:** Plain.
- **Details:** The settings of a pool stand in the guide "Managed spells", which is published.
- **Why:** `decisions/INDEX.md`, D11, D16, D17, D18, D43, D48 and D54. The other decisions stand with their tickets
  in the canvas.
- **Still open:** 5 questions, at the end of this document, under "Open questions: Creations".

### Component: Nexus

Only the access rules are worked out here, for #419, #421, #423 and #425. The rest of this entry comes with the talk
about rooms, question 6 on #398.

- **Signed off:** Not yet. This is a draft.
- **Job:** Gives agents and tools a room on a live world. A room is a container of policies and features. Through
  them, the user decides how tools work with it, and Melder makes that easy (D51). It's no protection against code
  that means harm (*published*).
- **Promises:**
  - The kind of room says how much an agent may change (D52). A static room uses the objects that exist already, and
    creates none. A capability room also creates objects and links. A codegen room runs code as well.
  - A policy does what its name says, in every call of the room: in the views, also over several worlds, in the
    commands, and in what gives out code. Otherwise, it isn't the user who decides (*proposed*, from D51). *Not kept
    today:* #419, #421, #425 and #428.
  - What is hidden is out of reach. A hidden spell gives no description, no permissions, no members, no code and no
    live object.
  - A room reaches only the worlds that it's linked to, through every call (*published*). *Not kept today* by the
    research commands: #428.
  - A room can ask what is withheld from it. It learns that something is there, by its name or its id, and never
    what's inside: no description, no permissions, no members (*published*).
  - Source code has a policy of its own, and a room gets it until the user turns it off (*proposed*, #419). So
    hiding the class of a spell, or one of its members, doesn't touch the code, and the texts of these policies say
    so. The first lines of a class and the path of its file count as code.
  - A room gets the code of the spell that it asked for. The whole file is only for a room from which nothing is
    hidden, because a hidden spell can stand in the same file.
  - A room reads one set of rules for each world: the one that its Rift has chosen, or "default" (D45). A change
    takes hold at once in every room that reads that set. When it names none, it changes "default". *Not kept
    today:* #423.
  - A rule above closes everything below it (D50). So a hidden world hides its conduits and its spells, and a denied
    member stands in no list, and no command reaches it. *Not kept today:* #425.
- **What people see:** A read leaves out what is hidden, and doesn't say so. Whoever wants to know asks what is
  missing (*published*). A call for code that is withheld says that it's withheld. Setting a policy takes one call.
  When it can't take hold, the call raises, and says what to do.
- **Always holds:** One place decides what a room may see, and every call goes through it (*proposed*).
- **Used by, and uses:** Used by agents and tools. Spellbook tells it what has changed. Uses Aether, Conduit,
  Spellbook, DevOps Control Plane, MutationResearch and Crystallizer.
- **How we'll know:** `tests_components_design.md`
- **State:** Built. Known differences: #419, #420, #421, #423, #424 and #425. #428 collects them, with four more
  that have no ticket of their own. In a codegen room, the rules about conduits and spells don't hold for room code
  yet (D31, #338).
- **Made with:** Plain.
- **Details:** None.
- **Why:** What is published stands in the lesson "What you cannot see" (Advanced 15) and in the API reference.
  `decisions/INDEX.md`, D27, D31, D44, D45 and D50 to D52. The runs stand on #417, #419, #423 and #425.
- **Still open:** One question, at the end of this document, under "Open questions: Nexus".

## C2 Subcomponents Catalog

### Subcomponent: Ownership Transfer

- **Signed off:** Not yet. This is a draft. It's a part of ConduitWard, and stands on the same canvas.
- **Job:** Hands a spell over to another root conduit of the same world, which owns it from then on. It doesn't
  repair what the spell needs in its new place.
- **Promises:**
  - The spell moves with all its versions, and keeps its id (*published*). Nobody else can take that id in between
    (*recovered*, #361).
  - The stored objects move along, so a `unique` stays one object (*published*, D16). *Not kept today* when somebody
    melds it at the new owner meanwhile: #410. An object of a lineage stays with its lineage (*published*).
  - When the caller leaves the objects behind, Melder doesn't know them any more, and the new owner builds its own
    (*published*, D16).
  - What the spell depends on stays with the old owner, unless the caller takes it along (*published*, D16). So the
    new owner can start out broken, and it repairs that itself.
  - After a failed transfer, everything is as it was. What couldn't be taken back stands in the error and in an
    incident (D16). *Not kept today* for what the borrowers had (canvas 20).
  - The call says what it has done: who has lost the spell, and what couldn't be moved (*proposed*). *Not kept
    today:* it gives back its plan (canvas 18 and 19).
- **What people see:** While it runs, a meld of the spell is refused, and the error says that it's being transferred
  (*proposed*). *Not kept today:* the error says that the check of the spell has failed, and names no reason.
  Afterward, the old owner can't meld it any more (*published*). A transfer disposes nothing (*published*). One into
  another world is refused before anything has moved, and the error says what to do instead (the owner, 2026-11-07).
- **Always holds:**
  - A transfer goes under the spell's own lock, and the objects can be found at both owners until the spell belongs
    to the new one. Whoever builds a `unique` looks up its owner once more when it has that lock (*proposed*, #410).
    The second half is in the meld path (D18), so it's the owner's.
  - A transfer takes the spell's lock before those of the conduits. Otherwise it and a constructor that creates a
    child conduit can wait for each other forever (*proposed*, #410).
  - A transfer marks every spell that it affects, at both owners, and the next meld of each reads the mark
    (*proposed*, D20, D35). *Not kept today:* nobody is marked at the new owner. A class that waits there for the
    spell goes on waiting, until somebody checks the whole Book (#210, set aside by the owner on 2026-11-08). The
    address of the spell gets lost in the records, too, so what changes below it later doesn't mark the classes that
    borrow it (canvas 17). The mark that a transfer leaves on a conduit is left over from June 2026. On 2026-06-30,
    the owner had the mark put on the spell instead, for a notch and a cleanup. The transfer kept the old one, and
    nothing reads it (*proposed:* it goes, once this entry is agreed).
- **Used by, and uses:** Used by ConduitWard. Uses Aether, AethericFrame, Spellbook, Binding Pipeline,
  SpellCompiler, Creations, DevOps Control Plane and Crystallizer. It writes into both Spellbooks and onto the spell
  ("Where the borders leak" in `hld.md`).
- **How we'll know:** `tests_components_design.md`, under ConduitWard, cases 4 to 6 and 23 to 28.
- **State:** Built. Known differences: #210 and #410. Without a ticket yet: canvas 16 to 22.
- **Made with:** Plain.
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D16, D18, D20 and D35. The runs stand on #410, and in the task
  `recheck_contract_consumers_when_provider_changes`.
- **Still open:** One question, at the end of this document, under "Open questions: Ownership Transfer".

### Subcomponent: ConduitCluster Auto-Sharing

- **Signed off:** Not yet. This is a draft. It's a part of AethericFrame, and stands on the canvas of Conduit,
  `../canvases/conduit.md`.
- **Job:** Lets a group of roots share the spells that are bound for a cluster, and keeps one object of each for the
  whole group.
- **Promises:**
  - Every member can meld every cluster spell of the others, and all of them get the same object. For that, the
    members have to be linked, and a leader has to be elected (*published*).
  - The members follow the owner of a spell from version to version (*proposed*, D33). *Not kept today:* after a
    notch, they have nothing (canvas 13).
  - A cluster spell that is bound later is shared as well (*proposed*). *Not kept today* until somebody refreshes
    the shares (canvas 16).
  - Whoever leaves gives back everything that the cluster has lent it, and what the two have shared by themselves
    stays (*recovered*). *Not kept today* after a notch (canvas 14). The same goes for everybody when the cluster is
    deleted (*proposed*). *Not kept today* (canvas 15).
  - Another leader keeps the object. Deleting the cluster closes it (*published*).
- **What people see:** Without a leader, a meld is refused, and the error says so. When something can't be shared,
  also because two members aren't linked, the join raises at its end, and names who is missing what. The conduit is
  a member all the same (*proposed*). *Not kept today:* nobody is told (canvas 17).
- **Always holds:**
  - A conduit is in one cluster at most (*recovered*).
  - A root that has ended is in no cluster (the owner, 2026-10-14).
  - The object of a cluster belongs to the cluster, and to none of its members (0.2.8237).
- **Used by, and uses:** Used by AethericFrame, which owns the clusters, and by Conduit at the end of a root. Uses
  Conduit for links and pulls, Creations, DevOps Control Plane, Transaction Admission Plane and Crystallizer.
- **How we'll know:** `tests_components_design.md`, under Conduit, cases 13 to 17.
- **State:** Built. Known differences, without a ticket yet: canvas 13 to 17.
- **Made with:** Plain.
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D33. The other decisions stand with their tickets in the canvas.
- **Still open:** One question, at the end of this document, under "Open questions: ConduitCluster Auto-Sharing".

## Open questions

What the owner and the team still have to work out, sorted by part (the owner, 2026-12-25). Until a question is
answered, everything stays as it is today. Its answer then moves up into the entry of the part, and the question
goes. A number after "canvas" is from the canvas of that part.

### Open questions: SpellCompiler

1. A class with both `__new__` and `__init__`: only `__new__` counts. Was that meant?
2. A shape that Melder doesn't read, such as `Sequence[Handler]` or two types in a union: nobody is told, and the
   meld fails with Python's own error. Should conjure say it?
3. With #390 repaired, a subclass can no longer redirect what its base asks for by giving that name to something
   else. That works today when the annotations are text. It has to stand in the release note.

### Open questions: Binding Pipeline

1. **What do people and agents want to do with objects that exist already?** The owner wants that worked out first
   (2026-12-25). Somebody who has ten of them, and wants to meld them, should have a way to do that. Today, that
   works under ten names, as long as their data differs. The next two points are parts of it, and so is the purge
   under Creations. What was thought about it before stands on #214.
2. **Does Melder still know a thing once it has changed?** (canvas 10, #409) The data of a living object changes
   after its bind, or a value in a class that is bound. Today, Melder then doesn't know it any more.
   `check_if_bound` says no, `ensure_bound` raises, and under another name the same object becomes a second spell.
   *Proposed:* whoever asks with an object is asked first whether this very object is bound, and only then by its
   data. Its id stays the one from its bind.
3. **What tells two objects apart that look alike, such as two queues?** (canvas 7, #462) *Proposed:* for an object
   that exists already, the name under which it's bound joins its id. A class and a function keep their code as
   their id. It makes an exception from D6, by which the way something is bound isn't part of the id.
4. **Does somebody have to hand over the index to stage or notch a version?** (#465) The index is there in any case.
   *Proposed:* no. The version that somebody names knows its index, and the spellframe and the binding name lead to
   it, too (D10). It stays as an argument that can be left out.
5. **Do comments and docstrings count for the id?** On 2026-12-25, the owner said that they should be in it, too. On
   2026-10-18, it was decided that they aren't. *Proposed:* they stay out, because a corrected typing error would
   make a new spell, and comments aren't there any more once Python has loaded the code.
6. **What are `add_to_spell_index` and `remove_from_spell_index` for?** (D10, D56) The owner wants the life cycle of
   a version and its index understood first (2026-12-25). The canvas has it as a table. A version can't go to the
   index of another spell any more, and it can't be alone in one without being active. *Proposed:* both calls go.
   Whoever wants a version somewhere else cleans it up, and binds it there, as a spell of its own or with
   `bind_inactive`.

### Open questions: Spellbook

1. **May somebody end a Book while its root still lives?** (canvas 1) *Proposed:* no. It's refused, and the error
   names the end of the root, which ends both. A Book that hasn't conjured can be ended as today.
2. **How does a spell that is in use get another permission?** (canvas 11) *Proposed:* like every other setting of a
   binding: somebody cleans it up, and binds it again. After the bind, its fields can only be read. That must not
   touch what a warm meld reads (D18).
3. **Does the setting `disposal` go?** (canvas 3 and 15) It does nothing today. *Proposed:* yes, and so do the two
   arguments of `configure_aether_frame`. The names of the methods say everything, and no reason for the switch was
   found. It's a breaking change, so it goes with question 3 on #398, from when on people can count on what is
   public. The same goes for canvas 6.
4. **Does `with book:` go?** (canvas 8) Today, it only holds a lock. *Proposed:* yes, because everybody expects
   something else from it. `with book.conjure() as root:` does that.

### Open questions: Conduit

1. Canvas 1: somebody uses a child conduit through an old reference. *Proposed:* as long as it lies in its pool, it
   refuses, like a spell space. That can be done without adding anything to a warm meld, and what it costs the
   return has to be measured first. Once somebody else has the conduit, nobody can tell an old reference from a new
   one, so the guide says that a scope isn't used after its end.
2. Canvas 5: which calls open their own window? *Proposed:* all of them. Whoever wants several changes in one opens
   the window, as today.
3. Canvas 10: the faster shape of `meld`. *Proposed:* together with the question from when on people can count on
   what is public (question 3 on #398), because it changes a public call.
4. #381: one class for both kinds of world, or two.

### Open questions: ConduitWard

1. Canvas 1: what does `read` stop? *Proposed:* the borrower gets an object that is there, and is refused before a
   new one would be built. A warm meld may not get slower for it (D18), so it's settled where a spell is checked.
2. Canvas 6: does a link end with the last spell that is lent over it? *Proposed:* no. A link was made on purpose.
   It ends when somebody ends it, or one of the two conduits.
3. Canvas 7: somebody takes back a spell by hand that a cluster or another spell still needs. *Proposed:* it goes,
   as today, and the call says who else had asked for it.

### Open questions: Meld

1. Canvas 10: do the hooks of a spell also run when it's built for another one? *Proposed:* the `activation` hook
   does, once for each new object, because its text says that it's there to set the object up. The other two stay
   with the meld that somebody asked for. A spell without hooks must not get slower by it.
2. Canvas 11: what becomes of an object whose `activation` hook fails? *Proposed:* an object is there once its hooks
   are through. So nobody else gets it before that, and when a hook fails, it isn't kept. The price: others who want
   that object wait for the hook, too.
3. Canvas 7: one meaning for a text. *Proposed:* as in `meld`: a text is a name, and an id has its own `spell_id`.
   It's a breaking change, so it goes with question 3 on #398, from when on people can count on what is public.
4. Canvas 8: arguments that are stored on a spell. *Proposed:* together with MutationResearch, because they were
   made for its versions. Until then, nothing leads people to that call.
5. Canvas 3 (#297): connect the mark of change control, or take out the question? *Proposed:* take it out when the
   marks are talked about (#385, #386 and #387), because D35 has a mark for this already.

### Open questions: Creations

1. Canvas 3: a dependency is purged, and then its user is melded once more. Is the order kept there, too?
   *Proposed:* yes. Agents work exactly like that, and no error tells them. It takes a number on each object, and
   what that costs a warm meld has to be measured first.
2. Canvas 2: what happens when a `unique` function returns `None`? *Proposed:* the meld raises, names the function,
   and says that there is nothing to keep.
3. Canvas 4: may an object that is finished late land in the next use of a scope? *Proposed:* no change here, and
   the guide says that a scope is only ended when nothing works in it any more. What a child conduit does when
   somebody still uses it after its return is a question for Conduit (#436).
4. Canvas 5: what becomes of the `many` objects that a new owner has built itself, when the spell arrives by a
   transfer? *Proposed:* they stay, and end with their scope (D11). Only an object that needs the same place is
   replaced, as decided on 2026-10-14.
5. D54 (#460): an object that exists already is purged, and its disposal methods run. Nobody can build it again, so
   what does the next meld give? *Proposed:* it raises, and says to bind a new one. Today, it gives the same object.

### Open questions: Nexus

1. How the policies of a codegen room hold for the code that runs in it (#338). The owner designs that with the
   architect (D31).

### Open questions: Ownership Transfer

1. Canvas 16: what do the borrowers get after a transfer? It was asked on 2026-10-16. *Proposed:* by default, every
   borrower loses the spell, whichever way it borrows, because a transfer is no working setup (D16). With
   `force_unshare=False`, each one borrows from the new owner afterward, in the same way and with the same
   permission, and a cluster that both owners are in shares it from the new one. Whoever can't follow, because a
   policy forbids it, loses it. In both cases, the call names who has lost it.

### Open questions: ConduitCluster Auto-Sharing

1. Canvas 13: does a cluster follow a notch? *Proposed:* yes, by sharing the whole index instead of one version.
   Then canvas 14 is settled, too.
