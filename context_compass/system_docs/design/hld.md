<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Melder: high-level design

**Signed off:** Not yet. This is a draft. It's draft 55, of 2026-12-30.

It is worked back from what is there: the README, the docs, the published design in `architecture_and_design/`, the
release notes, and the owner's dated decisions on the tickets. It describes Melder at source 0.2.8346.

How to read it:

- **D1, D2 and so on** are decisions of the owner. Each stands with its day and its record in `decisions/INDEX.md`,
  next to this file.
- *Published* means that the README or the docs promise it to users today.
- *Proposed* is the architect's suggestion. *Open* means that nobody has answered it.
- Everything else was worked back from the texts above. The owner hasn't said yet whether it was meant.
- A number with # is a ticket in this repository.

## For the owner

**What it is for.** Melder keeps the objects of a running Python program as a graph that stays alive. A program
registers what exists, Melder checks the whole graph once, and then it hands out objects, each with the lifetime
that was chosen for it. Other containers forget the graph after that. Melder keeps it, so that people and agents can
look into it, change it while the program runs, and build it again after a restart.

**Who gets something out of it.**

1. Somebody who writes an application: wiring that is checked before the program starts, and objects that end when
   their scope does.
2. An agent that works inside a running program: a world that it can read, change and repair without a restart.
3. Somebody who builds a platform on Melder, such as MelderOps: both of these, inside a system of their own.

Melder is built for agents, and a person's program lives by the same rules (D32). An automatic world is checked
once, and then stays as it is. In a dynamic world, a person's program stops at the error, and the person corrects
the wiring.

**What it promises.**

- Nothing is wired by magic. What isn't registered isn't found, and two candidates for one place are an error (D9).
- In an automatic world, what a Spellbook has bound stays as it is from conjure until its root ends (D3, D4).
- In a dynamic world, a change goes through, also when it leaves something broken. Melder then says what is broken,
  and how to go on (D13, D14, D25).
- What Melder records about its own structure is never wrong, and never stuck (D1).
- Changing, checking or repairing one spell never holds up the others (D17).
- An object belongs to the scope that built it, and ends with it (D11).
- An old version stays until somebody removes it, and going back to it is one call (*published*).
- Cleanup is required in everything, as a design philosophy: whatever holds a reference releases it when its scope
  ends, once and in a fixed order. One owner is responsible for each thing that has to be ended, every design says
  who owns what and when it's released, and nothing is left to the garbage collector (D57, D64).

**What it never does.**

- It doesn't manage agents, plan their work, or settle it when two of them collide (D2).
- It doesn't police the user's own objects (D1).
- It is no protection against hostile code. Its rooms are no sandbox (*published*).
- It doesn't save live objects, only the structure that builds them (*published*).

**What it runs on.** Python 3.14 or newer, inside the program that uses it. So there is no server and no monthly
bill. It is meant for the free-threaded build. It needs no other package (D49). Today, installing it still brings
pip along. The license is Apache 2.0.

**What is still open.**

1. What a change marks for a recheck, and how far a check reaches (#392, #385, #386, #387). The owner takes this up
   after the design docs.
2. How the policies of a room hold for the code that runs in it, and what a room lacks for an agent's work (#338,
   #344, #345). What a room is for is decided (D51).
3. How the core and the three services on top work together, and what one agent may change for all the others in a
   process (#315, #317, #319, #321).
4. What the promise about public names will say. It gets made once the interface is stable, after 0.4 (D60).

| Document control | Value |
| --- | --- |
| Scope | The whole of Melder, at source 0.2.8346 |
| Status | Draft 55. Not signed off |
| Prepared and maintained by | melder_architect |
| Who decides | The owner: what is promised, and what it is for. The architect: how a promise is kept |
| Record | Design session #398, plan #397 |
| Design docs | `src_architecture_design.md` and `src_components_design.md`. Everything in them waits as a draft in the design patches, in `system_docs/patches/active/` |
| Earlier design | `architecture_and_design/`, last checked against 0.1.2 on 2026-08-29. It stays the public one |

**Decision requested:** none yet. The questions come first, one at a time.

**Where to start:** "Two kinds of world" in section 3. Most other things follow from it.

## 1. Outcome and limits

**Why it exists.** Other containers build a program's objects, and then forget how they hang together. When
something has to change, the program is stopped, changed and started again. Melder treats a change of structure as
something that the running program does and describes (*published*).

**Who uses it, and what counts for them.** All of this is *published*, unless it says otherwise.

- **Application developer.** Doesn't want to hand objects through every function, and wants to hear about a wiring
  mistake at the start. Today they do it by hand, or with another container. They need `bind`, `conjure` and `meld`,
  and nothing from the layers above.
- **Integrator.** Splits a large program into subsystems, or keeps tenants, plugins and tests apart. Needs borders
  that hold, and sharing only on request.
- **Agent,** and the harness that drives it. Works in a room on a live world: reads the graph, runs code, adds
  versions, switches between them, and repairs what is broken. Needs names that it can find, errors that say what to
  do next, and a world that goes on while it works (D2, D13).
- **Operator.** Works on a running system through a static room. That room creates nothing and links nothing, and
  can use the objects that are there (D52).
- **Platform builder,** such as MelderOps. Runs agents on top of Melder. Needs the record, the rebuild, and an
  interface that doesn't shift underneath (roadmap, #315).

**Inside.** Wiring and lifetimes. Links between subsystems, and separate worlds. Changing the structure of a running
program, and describing what that leaves. Recording the structure, and building it again. Rooms for tools and
agents.

**Outside.** Choosing an agent's next step, its role or its budget. The state inside an object. A database driver:
the caller brings the storage, as functions of their own. Isolation from code that means harm.

**Words that have two meanings.** The full list is `docs/reference/glossary.md`. In the design docs, these count:

- **World** is an AethericFrame. A **spellframe** is something else: the interface, or the category, that a spell is
  bound under.
- **Notch** makes another version of a spell the active one. The project also calls a step of Melder's own version
  number a notch. That one is a **version step** here.
- **Version** is a version of a spell, held by its index. Melder's own is a **release**.
- **Cleaning up a spell** takes its registration away. **Disposing an object** ends a live one. The first never does
  the second (D11).
- **Parked** is a version that belongs to an index and isn't the active one.
- **Broken** is a spell whose check failed. It stays registered, and melding it raises. A spell **owes a check**
  when something changed and its check hasn't run since.

## 2. Architecture drivers

In the order in which one wins over the next. The order is *proposed*.

1. **The structure is right, and never stuck.** Whatever public calls run, on however many threads, Melder's
   records never contradict each other, and no call waits without an end. One case breaks it (D1). *Not kept
   today:* a check of a whole Book beside a meld can freeze every later meld of that spell (#392). That holds
   for the whole runtime, and not only for what Melder starts itself: it is safe to use from many threads, and
   is built for free threading (D62). #410 and #415 break that today as well.
2. **A warm meld stays as fast as it is.** Nothing gets added between `meld()` and an object whose plan is ready. A
   change near that path is timed against the version before it, and a loss goes to the owner as a number, as on
   2026-11-28 (6 to 11 ns, accepted, #346). The README also says that Melder keeps up with `dependency-injector` and
   `dishka`. *Open:* the number behind that sentence, and who measures it.
3. **One change holds only what it changes.** A meld of a spell that isn't being replaced at that moment doesn't
   wait for it (D17).
4. **A fault reaches whoever can repair it.** In a dynamic world, a broken spell raises when it's melded, says what
   is wrong and how to go on, and has an open incident (D13, D14, D25). *Not kept today* for some changes: #385,
   #386 and #387, and joining a cluster ("After an error", section 5).
5. **The simple way stays simple.** A first program needs three calls, and never meets the layers above
   (*published*).
6. **A big part can be replaced behind its border.** The inside of Melder is to move to another language, one part
   after the other, while its interface stays. Which language isn't decided: the roadmap says Mojo, and it may be
   Rust (the owner, 2026-12-26). *Not kept today* in ten places ("Where the borders leak", section 3).
7. **Little to install.** Melder needs Python 3.14 or newer, and nothing else (D49). *Not kept today:* it still
   requires pip.

Three clashes are settled already:

- A right record comes before a fast bind. Slower binds are fine for it (2026-12-06, #359).
- The meld path comes before an easy fix. A defect beside it gets solved somewhere else (D18).
- An agent's progress comes before a clean undo. A failed check leaves the change standing (D13, D14).

## 3. Context and structure

**The border.** Melder lives inside one Python program. The application owns the entry point, the classes, and the
choice of what gets registered. Four things cross the border: calls through the package root, the work of agents and
tools through a room, records that go to the caller's own storage, and lines for the caller's own log. The drawing
is "C4, System Context" in `architecture_and_design/05_engineering_drawings/README.md`.

### Two kinds of world

The first conjure settles which kind a world is, and every later one inherits it (D3). This is the first cut of the
whole design.

| | Automatic world | Dynamic world |
| --- | --- | --- |
| Meant for (*proposed*) | A program whose wiring is known at the start | A program that changes while it runs |
| Checked | Once, at conjure | At conjure, at a late bind or a notch, and when a meld finds a check owed |
| After conjure | A Book's structure stays (D4). Whole roots come and go | Spells, versions, links, transfers |
| A fault at conjure | It refuses, and there is no conduit (D5) | The same |
| A fault later | Not possible in the structure, by D4 | The change stands, and an incident describes it |
| Who repairs | The developer, before the next start | An agent, while everything else goes on |
| Recorded | Nothing (D28) | The structure, when the Crystallizer is active |

### The parts

There are fifteen, with the names that the context docs use. The list holds for commit 9758736c4, and comes from
melder_design_eng's answer on #398.

*Registering, checking and building:*

- **Binding Pipeline** makes a spell out of a class, a function or an object. It decides the spell's identity and
  address, and holds which version of an index is active.
- **Spellbook** holds the spells of one Book, and conjures its one root conduit.
- **SpellCompiler** works out what a spell needs, checks it, and prepares how it's built.
- **Meld** is the only way from a spell to a live object. It checks whether the spell may run, runs a check that is
  owed, and builds the object or finds it.
- **Creations** keeps the live objects, one store for each lifetime, and ends them newest first. The managed pools
  stand beside it.
- **Conduit** is the scope in which objects are resolved, and the public door to a conjured world.
- **ConduitWard** decides which conduit may borrow which spell: links, contracts, lineage, and the transfer of a
  spell to another owner.

*The worlds:*

- **Aether** is the one root of the process. It creates and finds worlds, and hosts the services.
- **AethericFrame** is one separate world, with its mode, its conduits, their names and their clusters.

*Order among changes, and what is known about them:*

- **Transaction Admission Plane** lets changes in one world run side by side when they touch different things, and
  one after another when they don't.
- **DevOps Control Plane** knows, for one world, what is valid, what owes a check, what is broken, and what was
  changed.
- **Aetheric Mediator** does the job of the admission plane above the worlds: for creating a world, and for loading
  a record.

*The services on top:*

- **Crystallizer** records the structure of a world as plain data, and builds it again.
- **MutationResearch** keeps the history of versions, and shows what a candidate would change before it's bound.
- **Nexus** gives agents and tools limited access to a live world, through rooms. The user decides with policies
  what a room gives them (D51).

### Rules between the parts

- Sharing is a pull. The conduit that wants a spell asks for it, and names the owner (*published*).
- Two worlds never link (*published*).
- The Aetheric Mediator knows nothing about the Aether (D24).
- The Crystallizer builds a world through the same public calls as anybody else (D29).
- MutationResearch answers from what the Crystallizer holds, and never acts (D41).
- Nexus creates a world through a Spellbook, and hands out a conduit (D44).
- A borrower follows the lender's index (D33).
- *Proposed:* only one part writes a piece of data, and the others go through its methods.
- *Proposed:* a change is whole before Melder tells anybody about it ("After an error", section 5).
- *Open:* which service may call which, and through which gate (#321).

### Where the borders leak

The design engineer compared this with the source on 2026-12-24 (#398). Ten places write another part's private
data. The first search had found four of them.

1. ConduitWard writes the maps of two Spellbooks, and the spell's owner, when a spell is transferred.
2. Conduit writes ConduitWard's data when a scope is created or goes back to its pool, and when an upgrade fails.
3. Spellbook writes Meld's lookup fields when it wires a conduit.
4. SpellCompiler writes the finished plan into the creation context, which belongs to Meld.
5. Conduit writes Meld's lookup fields, too.
6. Spellbook writes fields of a Conduit, and the link policy in ConduitWard, when it wires the two.
7. Spellbook writes marks on its spells, such as the one for active, which belong to the Binding Pipeline.
8. Meld writes marks on a spell, and so does a transfer in ConduitWard.
9. Aether writes the configuration of a world.
10. Nexus writes into a Spellbook.

And every part except the Aetheric Mediator is in one circle of uses. This matters for the roadmap. Its first
step to another language, in 1.2, takes the compiler and the resolution out, and places 3, 4, 5 and 8 lie on that
border.

## 4. Alternatives and decisions

The owner's decisions stand in `decisions/INDEX.md`, each with its day, its record, and what was turned down. These
are the ones that shape the whole. What would open one of them again is *proposed*, because it isn't on record.

- **Who is it built for?** Agents. A person's program lives by the same rules (D32). *Open again when* people who
  only want links keep running into rules for repair.
- **One kind of world, or two?** Two, and the first conjure settles which (D3, D4). The price: links, clusters and
  new versions need the dynamic kind.
- **What happens when a change fails its check?** It stands, and somebody repairs it (D13, D14). Turned down:
  undoing it. The price: a program can go on with a broken spell in it. *Open again when* faults like these stay
  silent.
- **What does a change hold up?** Only what it changes (D17, D18). Turned down: one window over a whole Book. The
  price: a check has to go spell by spell.
- **Who settles it when two agents collide?** The agents (D2). Turned down: sending every cleanup through admission.
  The price: Melder has to describe well what was left broken.
- **Where does a spell's identity come from?** From its code (D6). Turned down: the settings of the bind call. The
  price: the same class can't be bound twice under one regime of ids.
- **What tells two classes of one name apart?** Their binding signature: the module isn't part of the address
  (D84). The price: a second class of a name says a binding name or a spellframe, and since 0.2.8384 a
  lookup by the class takes only that class or a version of it (D53, #408).
- **How is a world built again?** Through the normal public calls (D29). Turned down: special loaders. The price:
  what can't be called again is missing afterward, and the report names it.
- **One check for everything, or one for each spell?** Both, kept apart (D36). How far the small one reaches from a
  change is open (#392).

### Architecture and methods

The owner chose the first three for the whole system on 2026-12-26 (D59, #398), and the last two on 2026-12-27
(D61), and the free-threading page on the same day (D63). The entry of each part repeats them on its line "Made
with", and an exception stands at its part.

| Question | Chosen, with its category | What it gives and costs here | Goes together with | What would change it |
| --- | --- | --- | --- | --- |
| What may others count on? | `contracts/a_package_for_others` | People install Melder, call it and hook their own code into it, and MelderOps builds on it. It gives one list of what is public, and a promise of how long that holds. The price: once the promise is made, every public name holds for years, and nothing is renamed in place. That begins when the interface is stable, after 0.4 (D60) | `principles/information_hiding` | Everybody who uses Melder is in this repository |
| What does a part hide? | `principles/information_hiding` | The inside of each part is to move to another language (driver 6). Each part says what it hides and what it promises, and the others use only that. The price: an interface for each part, to write down and to keep. The ten places in "Where the borders leak" become known differences, each with a ticket | `deployment/modular_monolith` | No part is to be replaced any more |
| What ships on its own? | `deployment/modular_monolith` | Nothing: one package with one release (D58). Each fact belongs to one part, and only that part changes it. A check in the build notices a new use that goes past a part's public way in. The price: the check is one more thing to keep, and adding it is a code change that the owner approves | The two above | A service ships on its own after all |
| Who decides what? | `domain/responsibility_driven` | Each decision gets one owner that has the facts, and only that owner changes its own state. That is the rule that the ten places in "Where the borders leak" break. The price: the design says who coordinates and who decides, for everything that starts work, and that is more to read | `principles/information_hiding` | Most parts turn out to be plain records with few rules |
| What runs side by side, and who waits for it? | `concurrency/structured_concurrency` | Work that Melder starts has a parent that waits for it: the phases of a conjure, and a load that runs in parallel. By the same rule, Melder waits for the calls inside a scope or a plan before it ends or replaces it, as the gates do (D18). The price: the exceptions have to be written down (below) | `deployment/modular_monolith` | Melder starts no work of its own, and nothing waits for a call to end |
| Who may use what, from how many threads? | the free-threading page of `concurrency` | Melder is built for free threading (D62). Each value that changes has one part that owns it, and each part says whether it is for one thread only, one object on each thread, or one object for all of them. The price: every part's design has to say this, and the drafts don't yet | `concurrency/structured_concurrency` | Melder is no longer built for free threading |

- **What of `modular_monolith` counts here.** One release, parts cut by their work, one part for each fact, and the
  public way in for everybody else. Its rules about transactions and database roles don't apply, because Melder has
  no database. *Open:* its rule against circles of uses. Today every part but one is in one circle, and which uses
  should go belongs to the talk about the core and the services (#321).
- **Two cases were walked through each set.** The ordinary one: disposal methods that a bind names are called (D54,
  #460). The names arrive in the Binding Pipeline, and Creations ends the objects. The one that went wrong: a check
  of a whole Book that held every spell, and was taken back (D17, #392). There, SpellCompiler writes a plan that
  belongs to Meld. With these three, each case has one part that decides, and the other part asks it.
- **Structured concurrency isn't thread safety.** It says who waits for work to end. What many threads may do with
  the same data is D62, and each part's design says it. Two places don't wait to the end. The end of a root gives
  the melds inside it one second, and goes on (D21). And when a phase times out, the error goes out while a unit
  can still be running, because a thread can't be stopped (by reading, not run).
- **Turned down:** a core with plug-ins (`extension/microkernel`), because no service ships on its own (D58). And
  staying plain, because then nobody notices a new write into another part's data.
- *Proposed,* for single parts and not chosen yet: `describing/state_machines` for what goes through states, such
  as a spell,
  `contracts/component_based` for the parts that move first, and `risk/formal_specification` where a rule hangs
  on the order of events.

## 5. Runtime behavior and information

**The ordinary way.** An application binds its classes, and conjures once. Melder checks the whole graph and hands
back a conduit. Each meld finds an object or builds one, by the lifetime of its spell. When a scope ends, its
objects are disposed, newest first. When one of them fails to end, the others still do, and all the failures are
raised together.

**Refused at the start.** Two classes offer one interface, and a third class asks for a single one. Conjure raises,
and names both candidates and the way out. There is no conduit, and nothing has run.

**A change that leaves something broken.** In a dynamic world, an agent adds a new version beside the active one,
and notches to it. Its check fails.

1. The notch stands. The agent's call raises, and names the version to go back to.
2. A meld of that spell raises the report, and so does a meld of anything that is built on it.
3. An incident is open. It says what is broken, and which change did it.
4. Every other meld goes on.
5. The agent notches back, or repairs the cause. The next meld checks again, and Melder closes the incident.

**Two at the same moment.** Two binds that touch different things run side by side. When they touch the same thing,
the second one waits for the first. That has a limit, 30 seconds by default, and then it raises and names who holds
it. A meld never joins that line. When it needs a spell that another thread is binding, it's refused at once (D19).

**After a restart.** A new process reads the record, looks for what would stop it, and builds the world through the
public calls. Spells keep their ids, and everything else gets a new one. The report names what couldn't be built.
A load never builds over something that is there, and one that fails takes back all that it has built (D73). So
there is no half-built world for agents to repair, which the owner had wanted as a second outcome on 2026-07-29.

**After an error.** What a failed call leaves behind depends on the call. This is how it is today, in a dynamic
world (melder_0's answer on #398):

- *Nothing has changed* after a failed link or its end, a pull or its removal, a transfer, an upgrade, or a
  load. When a transfer can't take something back, it says what.
- *The change stands, by decision,* after a bind or a notch whose check failed (D13, D14). When something goes wrong
  in a window of several binds, in a scan, or in the caller's own hook after a bind, it raises, and what was bound
  stays. The program stops there, and the user corrects it (the owner, 2026-12-25).
- *A part of it stays, and nobody has decided that,* after a pull of several spells or of a whole index, an index
  move, joining a cluster, and `cleanup_spell`.

Most of these raise. Two faults are silent: joining a cluster says nothing when a share is missing, and a hook that
fails after a link or a pull is dropped.

*Proposed,* as one rule for every structural change: a change is whole before Melder tells anybody about it. Then
everybody is told, also when one of them fails. That ends before the claims of the change are released, so that two
changes can't be told in the wrong order. The call raises at its end, and the error says that the change stands, and
who failed. The end of a scope works like that already (*published*). *Open:* what holds when a step of the change
itself fails, such as the one that puts a new spell into its world.

**Taking a change back.** Each structural change is one call, and most have a call that takes them back: a notch by
a notch, a link by its end, a transfer by a transfer. There is no general undo. A spell that was cleaned up has to
be bound again, and gets the same id in a new index. An upgrade and the end of a root can't be taken back. A
checkpoint builds an older state new, without the old objects.

**What everybody in one process shares.** Nine things exist only once in a process, and one agent can change them
for all the others, who aren't told (melder_design_eng's answer on #398). Three of them land in another agent's
work: the active research campaign, the parents that are staged for the next version, and the active profile of the
record. That there is one active profile was decided on 2026-07-05 (D40). Since 2026-12-19, Melder is identity-first
(D22). *Open:* should these three belong to the agent that sets them?

**Cleanup, and how it's used** (D57, D64). Cleaning up is a responsibility, in the sense of D61: a thing has it, as
it has what it knows and what it decides.

- *Whose job.* Everything that holds a reference releases it, and ends what it owns. Its one owner is responsible
  for calling it. A borrower never ends what it borrowed. It only lets go of its own reference.
- *When.* When the owner's scope ends, or when the thing is removed.
- *In which order.* What it owns ends first, then it releases its own references, and the logger goes last.
- *Again, and afterward.* A second call does nothing. Nothing uses the thing afterward, and a call that needs it
  raises.
- *From two threads.* Two threads that end the same conduit, Book or spell space are safe: one of them does it
  (*proposed*; by reading, the code does this, not run).
- *For whoever uses Melder.* A conduit and a spell space are ended with `cleanup()`, or by leaving their `with`
  block. A Book ends with its root, and not before (*proposed*). *Not kept today:* `cleanup()` on a Book whose root
  lives ends the Book and leaves the root. A Book's `with` block only holds the Book's lock, and ends nothing.
  `cleanup_spell` takes a registration away, and disposes nothing that was built (D11). The user's own objects are
  ended by the disposal methods that the user names (D54).

**Where each fact lives.**

- What is registered, and under which address: Spellbook and Binding Pipeline, for as long as the Book lives.
  AethericFrame knows which addresses of its world are taken, and the registry of spell ids knows which Book owns an
  id.
- Which version is active: the index of the spell, in the Binding Pipeline. The Book's map and the mark on each
  version are copies.
- Whether a spell may run: the verdict is in the DevOps Control Plane. A meld also reads marks on the spell and on
  the Book.
- The live objects: Creations, until their scope ends. A `many` without a disposal method isn't kept anywhere. An
  object that exists already is held by its spell, too.
- What is broken, and who changed what: DevOps Control Plane. It is gone with the world.
- The history of versions: MutationResearch, while it is active, and only for what was bound once the world was
  dynamic. A number in its journal is no identity, because it can be given again after a load (#400).
- The recorded structure: Crystallizer. It is in memory until somebody flushes a checkpoint, or until an automatic
  one is written, when `auto_flush_checkpoints` is on.

**What doesn't match yet.** These are known, and none of them gets repaired without the owner's word:

1. A check of a whole Book can freeze later melds of a spell (#392).
2. After some changes, a spell that is affected isn't marked, or isn't told (#385, #386, #387).
3. What a codegen profile denies about conduits and spells can still be done from room code (#338).
4. The README says that every structural change is recorded and reversible, and that a refused operation restores
   what it had moved. Neither holds for every call. What does hold stands above, in "After an error" and "Taking a
   change back".
5. `architecture_and_design/` says that nothing uses the Aetheric Mediator. Today, creating a world and loading a
   record both do. Five more mistakes in the drawings stand on #275.
6. The ten places in "Where the borders leak", and the one circle of uses.
7. Three calls go past the line that D4 draws, and the first two do so in a dynamic world as well.
   `Spellbook.cleanup()` takes the bindings from under a root that goes on, and its next meld fails with an internal
   error. Three public methods of `SpellIndex` change the index and nothing else, so two records contradict each
   other (#465). `disable_meld()` does nothing in an automatic world, and doesn't say so (melder_0's answer on
   #398).
8. Repaired in 0.2.8387 (#575).
9. A bind and a notch tell the others while they are still in the middle. When one of them fails, the rest is
   skipped. For research it was repaired in 0.2.8367 (#402, D78).
10. `unrestricted_module_mutations`, a setting of MutationResearch, is required, and nothing reads it.
11. Repaired in 0.2.8358 (#403, #405).
12. Repaired in 0.2.8358 (#404).
13. Repaired in 0.2.8384 (#408).
14. When a `unique` is transferred while somebody melds it, a second object can appear, and nobody ever closes it.
    Its melds can also freeze for good, as in #392 (#410). The docs promise that it stays one object.
15. Repaired in 0.2.8374 (#409, #411).
16. An object that was bound isn't known any more once its data has changed, and can then become several spells
    (canvas of Binding Pipeline, 10). D6 says that it registers once.
17. When a spell arrives at a new owner by a transfer, a class that waits for it there isn't told. After a bind, it
    is (#210, set aside by the owner on 2026-11-08).
18. A bind takes names of disposal methods for an object that exists already, and for a function, and never uses
    them. It doesn't say so. The configuration guide says that they are only looked for on a class. The README
    doesn't. By D54, they have to be called (#460).
19. Two link policies don't do what the reference says. With `block_all`, a conduit still links and borrows. With
    `whitelist_all`, a spell that was bound with `block` still can't be borrowed in the ordinary way (#422).
20. The rules of a room don't hold everywhere (#428). What a rule hides still comes out in some places: the code of
    a class (#419), and descriptions and permissions in the calls over several worlds (#421). Three rules hide
    nothing (#425). A change of the rules that names no set was ignored by open rooms until 0.2.8367 (#423). And
    the README says that a static room can change nothing. It creates and links nothing, but it can use live
    objects, and that is meant (D52, #428). The docs promise that a room learns what is withheld by its name, and
    never what's inside.
21. Three promises about stored objects aren't kept in rare cases (canvas of Creations, 2 to 4, and #469 and
    #470). A `unique` function that returns `None` is called again. After a purge, an `override`, a notch, a new
    plugin or a transfer, a dependency can be closed before the object that was built on it (run on 2026-12-25,
    #457 and #438). And an object that is finished late can lie in a scope that somebody else uses by then.
22. What a borrower gets isn't always what the texts say (canvas of ConduitWard, 1, 2 and 10). With `read`, it can
    build like with `create`. An index link can lend a version that was bound with `block` (D90, #568).
23. Repaired in 0.2.8373 and 0.2.8375 (#552, #557, #559).
24. `disable_all_transactions_after_conjure` says that it refuses every new change once a world is live. A notch and
    the two index moves go through all the same (canvas of Conduit, 2).
25. A pause doesn't hold everything. `disable_meld()` doesn't stop the children and the spell spaces of a conduit,
    and a notch doesn't wait for a check that runs in a spell space (canvas of Conduit, 3 and 20).
26. In a cluster, a notch takes the spell away from the other members (canvas of Conduit, 13). What a cluster
    has lent goes back on a leave and a deletion since 0.2.8372 (#527), except after a load (#548).
27. Two different objects of Python's library or of an installed package that look alike count as the same
    spell. So the second one can't be bound, also under another name (#462). A package installed while the
    program runs, sharing its first name with one there before, counts from the next start (#525).
28. After a change at the lender, a borrowed spell can lose what it builds on, for the lender, too. It happens when
    the borrower melds it first (canvas of Meld, 1).
29. Beside other threads, a few calls can fail or wait forever: `cleanup_spell` while a linked root ends (#415),
    a bind beside `validate_resolution()` (#503), a first meld beside it (#502), and, by reading, a meld by name
    while a link comes or goes (canvas of Meld, 5).
30. When a conjure fails at its very end, it leaves a conduit behind that nobody was given (canvas of Spellbook, 4).
    D5 says that there is none.
31. A Book can lose its settings and hooks without a word, when its world shares one configuration (canvas of
    Spellbook, 2). And two arguments of `configure_aether_frame` raise whatever somebody passes, in a Book that was
    made without a configuration (3).
32. Repaired in 0.2.8361 (#464).
33. Repaired in 0.2.8367 (#492).

## 6. Delivery and operation

Melder is a library, so nobody runs it but the people who install it.

- **What it runs on.** Python 3.14 or newer. Older versions aren't supported, on purpose (*published*).
- **What comes along.** Nothing (D49). *Not built yet:* today, Melder still requires pip 26.3 or later, which it
  never uses. Where another package needs an older pip, the two can't be installed together. And on Windows, the
  README's own `pip install melder` stops when the pip there is older (melder_0's answer on #398).
- **What is public.** The API reference in `docs/reference/`. *Open:* whether the reference, the exports, the
  underscores and the types agree on it.
- **How long it holds.** Nothing is promised until the interface is stable, which comes after 0.4. That is when
  the promise about what is public gets made (D60). Until then, a break is announced in the release note under
  "Breaking change", with the way to upgrade, and a renamed call got no alias so far. The roadmap *proposes* for
  afterward: protect the contracts from 0.5 on, and announce a removal at least one minor series ahead.
- **Releases.** The owner decides each one. They are small, and every file is signed (*published*).
- **Who helps** when something breaks that somebody built on Melder: *open*.
- **How it's delivered.** As one package with one release, and the three services are in it (D58).
- **Where it goes.** The roadmap is a draft: a stable interface by 0.5, the full runtime and a second license by
  1.0, then another language inside. Compiler and resolution move in 1.2, the backend in 1.4, Nexus in 1.6 and
  Crystallizer in 1.8, and 2.0 completes it. The roadmap names Mojo. The owner hasn't decided between Mojo and
  Rust (2026-12-26), so the design counts on one thing only: a part can be replaced behind its border.
  MutationResearch has no place in that list yet. Async comes later, too, as a kind of conduit of its own (D46).

**What could go wrong.**

- **The first step to another language crosses borders that leak.** The sign: a change in SpellCompiler or Meld
  needs one in another part, too. The answer: each design entry names the border of its part, and the leaks are
  closed before 1.2.
- **A rule that suits an agent surprises a developer.** The sign: people take a dynamic world for its links, and get
  repair rules that they didn't ask for. The answer: it's meant that way (D32), so the docs say it before somebody
  chooses.
- **The README promises more than there is.** The sign: section 5, "What doesn't match yet". The owner decides, line
  by line, whether the text changes or the code does.

## 7. Verification and continuation

Which kind of promise is proven how comes into `tests_architecture_design.md`, which isn't written yet. Until then,
what stands as "not kept today" comes from the tickets, and the architect hasn't checked the rest against the code.

**Next:**

1. The owner answers the open questions, one at a time, and says which of the recovered lines were meant.
2. Every object of the runtime gets a canvas first: a short sheet about it as it is today, and why (#430). Its
   design document comes after that, and is agreed with the owner. Only then does the object change. That is the
   owner's rule of 2026-12-24. What stands in the design patches so far is a draft for these talks. The canvases of
   Creations, ConduitWard, Conduit, the Binding Pipeline, Meld and Spellbook are there, and their entries are
   written out.

**Revision history:**

- 2026-12-24, draft 1, melder_architect: first version, worked back from what exists (#398).
- 2026-12-24, draft 2, melder_architect: what an automatic world really keeps, and pip, after melder_0's answers.
- 2026-12-24, draft 3, melder_architect: what stays after an error, and which changes can be taken back.
- 2026-12-24, draft 4, melder_architect: 16 more decisions, from the old notes (#401) and a second search, among
  them who Melder is built for. All of them stand in `decisions/INDEX.md` now. New: what everybody in one process
  shares.
- 2026-12-24, draft 5, melder_architect: the design docs are begun. One rule for telling the others about a change
  is proposed, after melder_0's answers A and B.
- 2026-12-24, draft 6, melder_architect: the owner decided that Melder requires no other package (D49).
- 2026-12-24, draft 7, melder_architect: corrected after the first comparison with the code (#398): ten places that
  write another part's data, and one circle of uses. New are the decisions about rooms, D50 to D52, and about class
  annotations, D53.
- 2026-12-24, draft 8, melder_architect: Creations, after its canvas (#438). The architect reads the code now.
  Corrected: what the owner had decided on 2026-10-14 about the end of a lender (D48).
- 2026-12-25, draft 9, melder_architect: ConduitWard and Ownership Transfer, after their canvas (#437), Conduit with
  the clusters (#436), the Binding Pipeline (#441), Meld (#439), and Spellbook (#440). New in "What doesn't match
  yet": 22 to 31.
- 2026-12-25, draft 10, melder_architect: the owner decided that disposal methods that a bind names are called,
  whatever was bound (D54, #460).
- 2026-12-25, draft 11, melder_architect: the owner decided that cleanup is a feature, and that every design shows
  it as required (D57, #467). The code follows the project's Python rules.
- 2026-12-26, draft 12, melder_architect: the owner decided that Melder stays one package with one release (D58).
  The language that the inside moves to is open: Mojo or Rust.
- 2026-12-26, draft 13, melder_architect: the owner chose the architecture and the methods of the whole system
  (D59): a package for others, information hiding, and a modular monolith. The promise about public names comes
  once the interface is stable, after 0.4 (D60).
- 2026-12-27, draft 14, melder_architect: the owner added responsibility-driven design and structured concurrency
  (D61), and said that the whole runtime has to be safe from many threads (D62).
- 2026-12-27, draft 15, melder_architect: the owner added the free-threading page of the concurrency methods (D63),
  and decided that cleanup is required in everything, to release references, with one owner responsible for each
  thing that has to be ended (D64).
- 2026-12-27, draft 16, melder_architect: cleanup is written as a responsibility, with how it's used (D64).
- 2026-12-28, draft 17, melder_architect: every part draft has a table of who owns what, how many threads may use
  it, and when it's released. New in "What doesn't match yet": 33.
- 2026-12-28, draft 18, melder_architect: the owner decided that a whole saved world is only loaded where no world
  of its name exists (D65, #416).
- 2026-12-28, draft 19, melder_architect: the owner deferred, as a known issue, that Melder can't save where its
  package folder can't be written (#488). New in "What doesn't match yet": 34.
- 2026-12-28, draft 20, melder_architect: the owner decided that Melder's cache moves to the user's cache
  folder, and is kept by version (D66, #488).
- 2026-12-28, draft 21, melder_architect: the owner decided that no program claims an ID, and that a load follows
  one line of saves (D67, #488, #510).
- 2026-12-28, draft 22, melder_architect: the owner decided that saved checkpoints and formations are kept by
  version, and that a new version moves them forward (D68, #488).
- 2026-12-28, draft 23, melder_architect: the owner decided that Melder migrates nothing that was saved (D69,
  #488), which takes the place of D68.
- 2026-12-28, draft 24, melder_architect: where Melder stores things is built (0.2.8354), and worked into the
  design docs (#488). Item 34 is gone.
- 2026-12-29, draft 25, melder_architect: what 0.2.8351 and 0.2.8355 repaired is off the list of what doesn't
  match (#391, #475, #489, #490, #491), and #502 and #503 are on it.
- 2026-12-29, draft 26, melder_architect: the owner decided that each checkpoint holds the whole world (D70,
  #512).
- 2026-12-29, draft 27, melder_architect: whole checkpoints are built (0.2.8356) and worked into the design
  docs (D70, #512).
- 2026-12-29, draft 28, melder_architect: the owner decided that a transfer refuses when an arriving object's
  place is taken (D71, #458), which replaces a sentence of D16.
- 2026-12-29, draft 29, melder_architect: wave 3 is built (0.2.8358). Items 11 and 12 are repaired, and a
  managed pool that is left behind is an exception (D72).
- 2026-12-29, draft 30, melder_architect: a load never builds over something that is there (D73, #499), and
  the half-built world is no longer open.
- 2026-12-29, draft 31, melder_architect: a managed spell isn't transferred without its objects while one is
  out (D74, #519).
- 2026-12-29, draft 32, melder_architect: D74 is built (0.2.8360) and worked into the component design.
- 2026-12-29, draft 33, melder_architect: saved plans follow what parameters mean (0.2.8361, #464), worked into
  the component design.
- 2026-12-29, draft 34, melder_architect: the owner decided how a managed object built with an override counts
  (D75, #459).
- 2026-12-29, draft 35, melder_architect: wave 4 is built (0.2.8363). The signed Binding Pipeline and Spellbook
  designs are worked into the component design.
- 2026-12-29, draft 36, melder_architect: the owner decided how a program of one file starts again (D76, #515).
- 2026-12-29, draft 37, melder_architect: a program of one file starts again (0.2.8362); a class that is gone
  refuses the load (D77, #515, #524).
- 2026-12-29, draft 38, melder_architect: what 0.2.8363 does with packages that come or are loaded again while
  a program runs is on #525.
- 2026-12-29, draft 39, melder_architect: the owner approved wave 5 (D78, D79, and notes on D45 and D64).
- 2026-12-29, draft 40, melder_architect: a module that is loaded again is looked up again (0.2.8364, #526).
- 2026-12-29, draft 41, melder_architect: the owner decided that recording loads no module (D80, #537).
- 2026-12-29, draft 42, melder_architect: the owner decided what a saved class names, and that a broken package
  stops no bind (D81, D82).
- 2026-12-29, draft 43, melder_architect: the owner decided that a SpellContract without a provider is a missing
  input (D83, #532).
- 2026-12-29, draft 44, melder_architect: wave 5 is built (0.2.8367) and its signed lines are worked into the
  component design.
- 2026-12-29, draft 45, melder_architect: the owner decided that two classes of one name are told apart by
  their binding signature, and that the address stays as it is (D84, #550).
- 2026-12-30, draft 46, melder_architect: what a cluster has lent goes back on a leave and a deletion (D85,
  0.2.8372, #527), and item 26 is corrected.
- 2026-12-30, draft 47, melder_architect: the owner decided what borrowers get after a transfer that keeps the
  shares (D86, #552).
- 2026-12-30, draft 48, melder_architect: the owner decided that a cluster follows a spell to its new owner
  after any transfer (D87, #559).
- 2026-12-30, draft 49, melder_architect: D86 and D87 are built (0.2.8373, 0.2.8375) and worked into the
  component design.
- 2026-12-30, draft 50, melder_architect: an id reads each thing once (0.2.8374, #409, #411); the owner decided
  what a lookup by id answers (D88, #558) and what meets a cluster's deletion (D89, #549).
- 2026-12-30, draft 51, melder_architect: the owner signed off borrow all (D92, #565), and decided that a borrowed
  index hands over no blocked version (D90) and that a lender can block a whole index (D91).
- 2026-12-30, draft 52, melder_architect: D88, D89 and the load of loans are built (0.2.8380) and worked in; the
  owner decided that a definition-only class that isn't supplied is a missing input (D93, #551).
- 2026-12-30, draft 53, melder_architect: a class annotation takes the class it names (0.2.8384, D53, #408); the
  owner signed off what a lender blocks and whitelists, the narrower setting winning (D94, #569).
- 2026-12-30, draft 54, melder_architect: a changed link policy is saved (0.2.8387, #575).
- 2026-12-30, draft 55, melder_architect: the owner signed off a cluster that shares everything (D95, D96, #518).
