<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: Binding Pipeline

**Signed off:** By the owner on 2026-12-25, at commit 414c04b7b, and again on 2026-12-28, at commit c4f2f3554, with
the two corrections below (#441). What stands under "Still to work out" isn't a part of it.

**Corrected after the sign-off** (melder_architect, 2026-12-25, from melder_design_eng's comparison on #441): odd
thing 4, and what counts for an object of Python's library inside another one, under `SpellCodeDigest`. Both changed
what the owner had agreed to, and the owner said yes to them on 2026-12-28.

The five modules and six classes of story #441, as they are today, at source 0.2.8346. A canvas says what an object
does, why it was built like that, who relies on it, and what looks odd. It changes nothing, and it promises nothing.
What the part has to do stands in its design patch, which is a draft: `component_design_patch_binding_pipeline.md`,
in `441_binding_pipeline`. The class `Spell` belongs to the story of the Spellbook (#440).

- **Read by** melder_architect on 2026-12-25, at commit b9c3d7386: every module to its end, the places in Spellbook
  that call them, the names of their tests, and the closed tickets for the reasons. The architect ran nothing. Where
  a line comes from a run, it says so.
- **A reason** is a decision of the owner with its day, or the fault that something prevents. A D-number stands in
  `../design/decisions/INDEX.md`. An epic, a story or a task without a number is a file in
  `context_compass/tickets/`.
- **What looks odd** has a number that never changes, so that a ticket can name it.
- **The words:** the *id* of a spell says what was bound. The *binding* says how: under which address, with which
  lifetime, and with which settings.
- **The context docs** have the rest: "Binding Pipeline (Bind, Spell, SpellIndex)" and "SpellIndex Mutation Surface"
  in `../src_components.md`.

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `Bind` | Checks what somebody wants to register, and makes a spell out of it | 1 to 4 |
| `SpellCodeDigest` | Works out the id: the code of what is bound, and the data of an object | 5 to 10 |
| `BindingManifest` | Keeps how a spell was bound, with a hash of its own | 11 |
| `SpellIndex` | Holds the versions of a spell, and says which one is active | 12 |
| `Scan` | Binds what a module has marked | 13 |
| `ScanBindMetadata` | The mark itself: what the decorator `scan_bind` was given | nothing |

**New finds:** 4 and 9. **With a ticket:** 2 (#460), 3 (#461), 5 and 10 (#409), 6 (#411), 7 (#462), 8 (#463), 11
(#241), and 12 (#465). **Stays like that:** 1. **Decided:** 13.

## The objects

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
     *Repaired in 0.2.8363 (added 2026-12-29).*
  4. **`bind_inactive` skips the checks that `bind` makes on what is bound.** Without a spell, `Bind.bind` gives
     back a decorator. The public `bind` refuses a missing spell before that, and `bind_inactive` doesn't: it fails
     with an internal `AttributeError`, and leaves nothing behind. It also parks a number or a text as a version,
     which `bind` refuses. *Run by melder_design_eng on 2026-12-25 (#441, #472).* Corrected on that day: it said
     before that this way in can't be reached.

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
     *Repaired in 0.2.8374 (added 2026-12-30).*
  6. **Data that is nested very deep doesn't count** (#411). Then only the class and the text of the object are
     left. So two objects that differ deep inside are taken for one. *Run by melder_0 on 2026-12-24.*
     *Repaired in 0.2.8374 (added 2026-12-30).*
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
     (#463). *From reading, not run.* *Repaired in 0.2.8363 (added 2026-12-29).*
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

## The life of a version and of its index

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

## What the owner added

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
