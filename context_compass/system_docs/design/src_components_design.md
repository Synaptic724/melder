<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# src_components_design.md: one entry for each part

Each entry says in its first line whether the owner has signed it off. A yes to the HLD signs off no entry.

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
- **Still open,** all for the owner, and as today until then:
  - A class with both `__new__` and `__init__`: only `__new__` counts. Was that meant?
  - A shape that Melder doesn't read, such as `Sequence[Handler]` or two types in a union: nobody is told, and the
    meld fails with Python's own error. Should conjure say it?
  - With #390 repaired, a subclass can no longer redirect what its base asks for by giving that name to something
    else. That works today when the annotations are text. It has to stand in the release note.

### Component: Binding Pipeline

Only what #409, #410 and #411 rest on is worked out here. The rest of this entry comes with its next piece.

- **Signed off:** Not yet. This is a draft.
- **Job:** Makes a spell out of a class, a function or an object that exists already. It decides the spell's
  identity and address, and holds which version of an index is active.
- **Promises:**
  - A spell's id is the code of what is bound. For an object that exists already, it's the code of its class and its
    data at the moment of the bind (D6, *published*).
  - The same code and the same data give the same id, whoever asks, from however deep in the program, and in every
    process. Different data gives a different id. *Not kept today:* #411.
  - The same object registers once (D6).
  - Working an id out takes time by the number of things that hang on the object, and not by the number of ways to
    reach them (*proposed*). *Not kept today:* #409.
- **What people see:** A second bind of the same thing is refused, and the error names what is bound already. Names
  of disposal methods that are given for an object that exists already are dropped, and nothing says so.
- **Always holds:**
  - Every version of an index is bound the way its first one was (D10).
  - Only a parked version can be moved to another index (*recovered*). No meld builds a parked version, so a move
    needs no pause (*proposed*, #410). On 2026-07-12, a pause was planned for moves and transfers, too, so that they
    work like a notch. It was never switched on.
- **Used by, and uses:** Used by Spellbook, and by everything that holds a spell. Uses SpellCompiler, which reads
  what a constructor asks for.
- **How we'll know:** `tests_components_design.md`
- **State:** Built. Known differences: #409 and #411.
- **Made with:** Plain.
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D6, D7 and D10. The runs stand on #409 and #410.
- **Still open,** for the owner (#409): the data of a living object changes after its bind. Today, Melder then
  doesn't know the object any more. `check_if_bound` says no, `ensure_bound` raises, and under another name the same
  object becomes a second spell. *Proposed:* whoever asks with an object is asked first whether this very object is
  bound, and only then by its data. Its id stays the one from its bind.
- **Parked by the owner** on 2026-09-19 (#214): whether disposal methods count that are named at the bind of an
  object that exists already. That had been accepted once, before the whole subject was put aside. Nothing of it is
  built.

### Component: ConduitWard

Only what #405, #410 and #422 rest on is worked out here, and the end of a link. The rest of this entry comes with
its next piece.

- **Signed off:** Not yet. This is a draft.
- **Job:** Says which conduit may borrow which spell, and carries the links and the contracts. It ends no object.
- **Promises:**
  - Sharing is a pull: the borrower asks, and names the owner (*published*).
  - A borrower follows the lender's index (D33).
  - After a failed link, pull, removal or sever, nothing has changed (*recovered*).
  - A policy says what a conduit takes part in. The table below has all five.
  - A transfer takes the stored objects along, so a `unique` stays one object (*published*, D16). *Not kept today*
    when somebody melds it at the new owner meanwhile: #410.
- **What people see:** After a pull, a removal or a sever, the next meld of a class that takes what has changed
  builds a new object. It is refused when nothing provides it any more. A child conduit that has stored such an
  object goes on handing it out, also when what it was built on has been closed (D48). A link or a pull that a
  policy forbids is refused, and the error names the conduit and its policy.
- **Always holds:**
  - A pull, a removal and a sever drop the stored objects whose class takes what has changed. The end of a lender
    counts like a sever. They are taken out of the borrower's store, and aren't disposed. Whoever works in the world
    cleans them up (D48). Only the store of the borrower itself is touched. Its child conduits keep theirs (D48),
    and so do its spell spaces and its cluster (*recovered*).
  - A borrower never gets more than the spell's own permission, except under `whitelist_all` (*published*). `block`
    is nothing that somebody can ask for, so a pull that asks for it is refused (*proposed*). *Not kept today:*
    #422.
  - A pull, a removal and a sever drop no other object than those (*proposed*). *Not kept today:* a sever, and the
    end of a lender, also drop an object whose class takes something through another link (#405).
  - When a conduit ends, letting go of its links takes nothing out of its store before it has been disposed (D11).
    *Not kept today:* #403.
  - A transfer goes under the spell's own lock, and the objects can be found at both owners until the spell belongs
    to the new one. Whoever builds a `unique` looks up its owner once more when it has that lock (*proposed*, #410).
    The second half is in the meld path (D18), so it's the owner's.
  - A transfer takes the spell's lock before those of the conduits. Otherwise it and a constructor that creates a
    child conduit can wait for each other forever (*proposed*, #410).
  - A transfer marks every spell that it affects, at both owners, and the next meld of each reads the mark
    (*proposed*, D20, D35). *Not kept today:* nobody is marked at the new owner. A class that waits there for the
    spell goes on waiting, until somebody checks the whole Book (#210, set aside by the owner on 2026-11-08). The
    mark that a transfer leaves on a conduit is left over from June 2026. On 2026-06-30, the owner had the mark put
    on the spell instead, for a notch and a cleanup. The transfer kept the old one, and nothing reads it
    (*proposed:* it goes, once this entry is agreed).
- **Used by, and uses:** Used by Conduit. Uses Spellbook, DevOps Control Plane and AethericFrame. It may take an
  object out of Creations only for the first line above.
- **How we'll know:** `tests_components_design.md`
- **State:** Built. Known differences: #403, #404, #405, #410, #422 and #426.
- **Made with:** Plain.
- **Details:** None.
- **Why:** `decisions/INDEX.md`, D11, D33 and D48. The runs stand on #399, in melder_0's comment of 2026-12-24.
- **Still open:** Nothing for what stands here. Whether an object is disposed when the lender ends before the
  borrower was asked on #403, and the owner had answered it on 2026-10-14 already: it isn't (D48).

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
  - Disposal methods are only looked for on a class. What a function returns has none, and neither has an object
    that exists already (*published*). The program ends those itself.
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
- **State:** Built. Known differences: #403 and #404, and canvas 1 to 5 and 10, which have no ticket yet.
- **Made with:** Plain.
- **Details:** The settings of a pool stand in the guide "Managed spells", which is published.
- **Why:** `decisions/INDEX.md`, D11, D16, D17, D18, D43 and D48. The other decisions stand with their tickets in
  the canvas.
- **Still open,** all for the owner. Until then, it stays as it is today:
  - Canvas 3: a dependency is purged, and then its user is melded once more. Is the order kept there, too?
    *Proposed:* yes. Agents work exactly like that, and no error tells them. It takes a number on each object, and
    what that costs a warm meld has to be measured first.
  - Canvas 2: what happens when a `unique` function returns `None`? *Proposed:* the meld raises, names the function,
    and says that there is nothing to keep.
  - Canvas 4: may an object that is finished late land in the next use of a scope? *Proposed:* no change here, and
    the guide says that a scope is only ended when nothing works in it any more. What a child conduit does when
    somebody still uses it after its return is a question for Conduit (#436).
  - Canvas 5: what becomes of the `many` objects that a new owner has built itself, when the spell arrives by a
    transfer? *Proposed:* they stay, and end with their scope (D11). Only an object that needs the same place is
    replaced, as decided on 2026-10-14.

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
- **Still open:** how the policies of a codegen room hold for the code that runs in it (#338). The owner designs
  that with the architect (D31).
