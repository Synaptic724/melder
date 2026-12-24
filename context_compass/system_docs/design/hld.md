<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Melder: high-level design

**Draft 3, 2026-12-24. Nobody has agreed to it yet.** It is worked back from what is there: the README, the docs,
the published design in `architecture_and_design/`, the release notes, and the owner's dated decisions on the
tickets. It describes Melder at source 0.2.8346.

How to read it:

- **D1, D2 and so on** are decisions of the owner, each with its day and its record. They stand in section 4.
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

Who comes first when two of them want different things is *open*. It is the first question.

**What it promises.**

- Nothing is wired by magic. What isn't registered isn't found, and two candidates for one place are an error (D9).
- In an automatic world, what a Spellbook has bound stays as it is from conjure until its root ends (D3, D4).
- In a dynamic world, a change goes through, also when it leaves something broken. Melder then says what is broken,
  and how to go on (D13, D14, D25).
- What Melder records about its own structure is never wrong, and never stuck (D1).
- Changing, checking or repairing one spell never holds up the others (D17).
- An object belongs to the scope that built it, and ends with it (D11).
- An old version stays until somebody removes it, and going back to it is one call (*published*).

**What it never does.**

- It doesn't manage agents, plan their work, or settle it when two of them collide (D2).
- It doesn't police the user's own objects (D1).
- It is no protection against hostile code. Its rooms are no sandbox (*published*).
- It doesn't save live objects, only the structure that builds them (*published*).

**What it runs on.** Python 3.14 or newer, inside the program that uses it. So there is no server and no monthly
bill. It is meant for the free-threaded build. While it runs, it needs nothing else. Installing it also brings pip
along, which Melder itself doesn't use. The license is Apache 2.0.

**What is still open.**

1. Who comes first when two groups want different things.
2. What a change marks for a recheck, and how far a check reaches (#392, #385, #386, #387). The owner takes this up
   after the design docs.
3. What an agent may do in a room, and what holds it back (#338, #344, #345).
4. How the core and the three services on top work together (#315, #317, #319, #321).
5. How long something written for today's version keeps working. The roadmap proposes a promise from 0.5 on.
6. Whether installing Melder has to bring pip along (section 6).

| Document control | Value |
| --- | --- |
| Scope | The whole of Melder, at source 0.2.8346 |
| Status | Draft 3. Not agreed |
| Prepared and maintained by | melder_architect |
| Who decides | The owner: what is promised, and what it is for. The architect: how a promise is kept |
| Record | Design session #398, plan #397 |
| Earlier design | `architecture_and_design/`, last checked against 0.1.2 on 2026-08-29. It stays the public one |

**Decision requested:** none yet. The questions come first, one at a time.

**Where to start:** "Two kinds of world" in section 3. Most other things follow from it.

## 1. Outcome and limits

**Why it exists.** Other containers build a program's objects, and then forget how they hang together. When something
has to change, the program is stopped, changed and started again. Melder treats a change of structure as something
that the running program does and describes (*published*).

**Who uses it, and what counts for them.** All of this is *published*, unless it says otherwise.

- **Application developer.** Doesn't want to hand objects through every function, and wants to hear about a wiring
  mistake at the start. Today they do it by hand, or with another container. They need `bind`, `conjure` and `meld`,
  and nothing from the layers above.
- **Integrator.** Splits a large program into subsystems, or keeps tenants, plugins and tests apart. Needs borders
  that hold, and sharing only on request.
- **Agent,** and the harness that drives it. Works in a room on a live world: reads the graph, runs code, adds
  versions, switches between them, and repairs what is broken. Needs names that it can find, errors that say what
  to do next, and a world that goes on while it works (D2, D13).
- **Operator.** Looks at a running system through a room that can change nothing.
- **Platform builder,** such as MelderOps. Runs agents on top of Melder. Needs the record, the rebuild, and an
  interface that doesn't shift underneath (roadmap, #315).

**Inside.** Wiring and lifetimes. Links between subsystems, and separate worlds. Changing the structure of a running
program, and describing what that leaves. Recording the structure, and building it again. Rooms for tools and agents.

**Outside.** Choosing an agent's next step, its role or its budget. The state inside an object. A database driver: the
caller brings the storage, as functions of their own. Isolation from code that means harm.

**Words that have two meanings.** The full list is `docs/reference/glossary.md`. In the design docs, these count:

- **World** is an AethericFrame. A **spellframe** is something else: the interface, or the category, that a spell is
  bound under.
- **Notch** makes another version of a spell the active one. The project also calls a step of Melder's own version
  number a notch. That one is a **version step** here.
- **Version** is a version of a spell, held by its index. Melder's own is a **release**.
- **Cleaning up a spell** takes its registration away. **Disposing an object** ends a live one. The first never does
  the second (D11).
- **Parked** is a version that belongs to an index and isn't the active one.
- **Broken** is a spell whose check failed. It stays registered, and melding it raises. A spell **owes a check** when
  something changed and its check hasn't run since.

## 2. Architecture drivers

In the order in which one wins over the next. The order is *proposed*.

1. **The structure is right, and never stuck.** Whatever public calls run, on however many threads, Melder's records
   never contradict each other, and no call waits without an end. One case breaks it (D1). *Not kept today:* a check
   of a whole Book beside a meld can freeze every later meld of that spell (#392).
2. **A warm meld stays as fast as it is.** Nothing gets added between `meld()` and an object whose plan is ready.
   A change near that path is timed against the version before it, and a loss goes to the owner as a number, as on
   2026-11-28 (6 to 11 ns, accepted, #346). The README also says that Melder keeps up with `dependency-injector` and
   `dishka`. *Open:* the number behind that sentence, and who measures it.
3. **One change holds only what it changes.** A meld of a spell that isn't being replaced at that moment doesn't wait
   for it (D17).
4. **A fault reaches whoever can repair it.** In a dynamic world, a broken spell raises when it's melded, says what is
   wrong and how to go on, and has an open incident (D13, D14, D25). *Not kept today* for some changes: #385, #386
   and #387, and joining a cluster ("After an error", section 5).
5. **The simple way stays simple.** A first program needs three calls, and never meets the layers above (*published*).
6. **A big part can be replaced behind its border.** The roadmap moves the inside of Melder to Mojo, one part after
   the other, while its interface stays. *Not kept today* in four places ("Where the borders leak", section 3).
7. **Little to install.** While it runs, Melder needs Python 3.14 and nothing else (melder_0's answer on #398).

Three clashes are settled already:

- A right record comes before a fast bind. Slower binds are fine for it (2026-12-06, #359).
- The meld path comes before an easy fix. A defect beside it gets solved somewhere else (D18).
- An agent's progress comes before a clean undo. A failed check leaves the change standing (D13, D14).

## 3. Context and structure

**The border.** Melder lives inside one Python program. The application owns the entry point, the classes, and the
choice of what gets registered. Four things cross the border: calls through the package root, the work of agents and
tools through a room, records that go to the caller's own storage, and lines for the caller's own log. The drawing is
"C4, System Context" in `architecture_and_design/05_engineering_drawings/README.md`.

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
- **ConduitWard** decides which conduit may borrow which spell: links, contracts, lineage, and the transfer of a spell
  to another owner.

*The worlds:*

- **Aether** is the one root of the process. It creates and finds worlds, and hosts the services.
- **AethericFrame** is one separate world, with its mode, its conduits, their names and their clusters.

*Order among changes, and what is known about them:*

- **Transaction Admission Plane** lets changes in one world run side by side when they touch different things, and one
  after another when they don't.
- **DevOps Control Plane** knows, for one world, what is valid, what owes a check, what is broken, and what was changed.
- **Aetheric Mediator** does the job of the admission plane above the worlds: for creating a world, and for loading a
  record.

*The services on top:*

- **Crystallizer** records the structure of a world as plain data, and builds it again.
- **MutationResearch** keeps the history of versions, and shows what a candidate would change before it's bound.
- **Nexus** gives agents and tools limited access to a live world, through rooms.

### Rules between the parts

- Sharing is a pull. The conduit that wants a spell asks for it, and names the owner (*published*).
- Two worlds never link (*published*).
- The Aetheric Mediator knows nothing about the Aether (D24).
- The Crystallizer builds a world through the same public calls as anybody else (D29).
- *Proposed:* only one part writes a piece of data, and the others go through its methods.
- *Open:* which service may call which, and through which gate (#321).

### Where the borders leak

The design engineer searched the source for one part that writes another's private data. There are four such places:

1. ConduitWard writes the maps of two Spellbooks, and the spell's owner, when a spell is transferred.
2. Conduit writes ConduitWard's data when a scope is created or goes back to its pool, and when an upgrade fails.
3. Spellbook writes Meld's lookup fields when it wires a conduit.
4. SpellCompiler writes the finished plan into the creation context, which belongs to Meld.

Some parts also use each other in a circle: Spellbook, SpellCompiler and DevOps Control Plane do, and so do
Crystallizer, MutationResearch and Nexus. This matters for the roadmap. Its first Mojo step, in 1.2, takes the compiler
and the resolution out, and both the third and the fourth place lie on that border.

## 4. Decisions

All of these are the owner's, and hold today. A number never changes. What was turned down stands with the decision, so
that nobody builds it again by accident. A new decision gets the next number, whatever its subject is.

### What Melder is

- **D1. The structure is the contract.** 2026-10-17, #209. Melder is a runtime that agents live and work in. A defect
  is structure that Melder records wrong or leaves stuck. The user's own objects aren't policed. So an old version that
  is still alive, or an object that keeps what it was built with, is no defect.
- **D2. Melder doesn't manage agents.** 2026-12-12 and 2026-12-15, #371. It gives them an interface to understand the
  system. When the changes of two agents collide, that is theirs to settle, and Melder describes what was left broken.
  Turned down: sending `cleanup_spell` through admission to keep two agents apart (#273).

### Worlds

- **D3. The first conjure settles the mode of a world.** 2026-07-20, named in #381. Every later conjure inherits it.
- **D4. Nothing changes in an automatic world after conjure.** 2026-12-22, #392. So it never needs a later check, and it
  has no gates. The code keeps this for each Spellbook: what it has bound, which version is active, what it shares and
  what it owns. The world itself can still gain a root from another Spellbook, and lose one (melder_0's answer on
  #398). *Open:* whether the decision means the Book or the whole world. The architect reads it as the Book.
- **D5. Conjure refuses a broken graph, in both kinds of world.** 2026-12-15, #372. It raises its report, and makes no
  conduit. Turned down on the same day: a dynamic conjure that hands out a broken conduit.

### Registering

- **D6. A spell's id is the code of the registered object.** 2026-10-18, epic `spell_identity_is_the_code`. How it is
  bound isn't part of the id, and has a hash of its own. The same object registers once, and a second bind is refused.
- **D7. One registry owns the ids.** 2026-12-09, #361. There is one for the whole process, or one for each world, as
  configured. A spell gets in at its bind. Turned down: claims in the admission plane, which would be slower.
- **D8. A spellframe is an interface.** 2026-11-07, #212. What is bound under a spellframe or a binding name is reached
  that way, and never by its class. Conjure refuses a consumer that asks for the class, and names the place where it is
  bound. Turned down: a second address by class.
- **D9. What is unclear is refused, and what is missing waits.** 2026-11-16, #328. Several candidates for one place are
  an error. A dependency without a provider waits as an input, at conjure and at a late bind.
- **D10. Every version of an index is bound the way its first one was.** 2026-10-25, story
  `notch_moves_signature_by_incoming_key_only`. So a notch never moves the address.

### Who owns what

- **D11. An object belongs to the scope that built it.** 2026-10-19 (#209) and 2026-10-24, epic
  `reassess_many_child_disposal_ownership`. Cleaning up a spell never disposes what it built. An object doesn't own the
  `many` objects that it was given.
- **D12. A spell owns its own parts, and a Spellbook owns its spells.** 2026-12-22, #384.

### Changing a running world

- **D13. A late bind that fails its check stays bound and broken.** 2026-12-09, #362. It registers and commits, and the
  check follows in the same call. An agent repairs the spell. Turned down: undoing the bind, which was built for #330
  and taken back before a release had it.
- **D14. A notch to a version that fails its check stands.** 2026-12-13 and 2026-12-14, #209. The call raises, and names
  the version to go back to. `validate=False` leaves the check to the first meld. It replaces the refusal of 2026-10-17.
- **D15. A spell is retired by one route.** 2026-11-30, #343. One at a time, and only in a dynamic world that allows
  binding.
- **D16. A transfer hands over stewardship, and not a working setup.** 2026-10-17, #209. When it fails halfway, it takes
  back what it can, and the error and an incident say what it couldn't (2026-12-13).
- **D17. Fixing one spell never stops the others.** 2026-12-23, #392. Turned down: holding a whole Book while it is
  checked. That had landed as 0.2.8347, and was taken back.
- **D18. The meld path and its lock stay as they are.** 2026-12-22, #392. Whoever replaces a spell's plan goes through
  that spell's creation gate: close, drain, replace, open. A check waits there for one second at most, and then raises.
  Turned down: a flag beside the lock.
- **D19. A meld that meets a spell in the middle of another thread's bind is refused at once.** 2026-11-22, #330. The
  caller tries again. Turned down: waiting for the bind.
- **D20. A cleanup tells the system what it affects.** 2026-12-21, #209. *Not built yet* in full: #386 and #387.
- **D21. The end of a root waits for one second at most.** 2026-12-12, #209. It closes its gates for good, gives the
  melds inside that second, and goes on with a warning.

### Order, and who acts

- **D22. Melder is identity-first.** 2026-12-19, #209 and #382. An identity is one actor on one thread. Above the
  worlds, a claim belongs to an identity, and a call inside its own open session joins that session. Turned down:
  claims that belong to a transaction.
- **D23. The admission plane keeps Books apart, and no new lock does.** 2026-12-06, #359. Slower binds are fine for it.
- **D24. The Aetheric Mediator doesn't depend on the Aether.** 2026-07-31, epic `aetheric_mediator_subsystem`. It stands
  above the planes of the worlds, and doesn't replace them.

### What Melder tells

- **D25. Every broken spell has an incident, and the root cause has one that they point to.** 2026-12-15, #372. Melder
  opens and closes them itself. An automatic world has none.
- **D26. Melder remembers who changed what, and why.** 2026-12-15, #372. The last 256 changes of each world, in memory.
  *Not built yet* in full: only a notch records why, a bind doesn't name its spell, and no public call reads the
  records. Creating or deleting a cluster, a new link policy and the end of a root leave none.
- **D27. Agents reach DevOps through their room.** 2026-12-16 and 2026-12-17, #379 and #380. The `devops_` commands
  serve only the conduits that the agent's Rift gives it. Turned down: an accessor on the Conduit.

### Recording and building again

- **D28. The Crystallizer is for dynamic worlds.** 2026-07-05, epic `agent_object_persistence_loop`. An automatic world
  records nothing.
- **D29. A world is built again through the normal public calls.** 2026-07-11, epic `crystallizer_v3_horizon_iteration`.
  There are no special loaders. Only configurations are loaded directly, because they have to come back as recorded.
- **D30. What was recorded comes back as it was,** also a version that is parked alone in its index. 2026-10-17, #219.
  *Not built yet.*

### Rooms

- **D31. The docs say what a codegen profile really limits.** 2026-11-21, #337. That is the Python that a room may run.
  What a profile says about conduits and spells doesn't hold for room code yet. The owner designs that with the
  architect (#338).

## 5. Runtime behavior and information

**The ordinary way.** An application binds its classes, and conjures once. Melder checks the whole graph and hands back
a conduit. Each meld finds an object or builds one, by the lifetime of its spell. When a scope ends, its objects are
disposed, newest first. When one of them fails to end, the others still do, and all the failures are raised together.

**Refused at the start.** Two classes offer one interface, and a third class asks for a single one. Conjure raises, and
names both candidates and the way out. There is no conduit, and nothing has run.

**A change that leaves something broken.** In a dynamic world, an agent adds a new version beside the active one, and
notches to it. Its check fails.

1. The notch stands. The agent's call raises, and names the version to go back to.
2. A meld of that spell raises the report, and so does a meld of anything that is built on it.
3. An incident is open. It says what is broken, and which change did it.
4. Every other meld goes on.
5. The agent notches back, or repairs the cause. The next meld checks again, and Melder closes the incident.

**Two at the same moment.** Two binds that touch different things run side by side. When they touch the same thing, the
second one waits for the first. That has a limit, 30 seconds by default, and then it raises and names who holds it. A
meld never joins that line. When it needs a spell that another thread is binding, it's refused at once (D19).

**After a restart.** A new process reads the record, looks for what would stop it, and builds the world through the
public calls. Spells keep their ids, and everything else gets a new one. The report names what couldn't be built. When
a step fails, everything is taken down again. *Open:* on 2026-07-29 the owner also wanted a second outcome, a half-built
world that agents repair. That work was closed unfinished on 2026-10-24. Does it still count?

**After an error.** What a failed call leaves behind depends on the call. This is how it is today, in a dynamic world
(melder_0's answer on #398):

- *Nothing has changed* after a failed link or its end, a pull or its removal, a transfer, an upgrade, or a load. When
  a transfer can't take something back, it says what.
- *The change stands, by decision,* after a bind or a notch whose check failed (D13, D14).
- *A part of it stays, and nobody has decided that.* A spell stays bound when the caller's own hook fails after the
  bind. In a window of several binds, the ones before the failure stay. The same goes for a pull of several spells or
  of a whole index, an index move, joining a cluster, and `cleanup_spell`.

Most of these raise. Two faults are silent: joining a cluster says nothing when a share is missing, and a hook that
fails after a link or a pull is dropped. *Proposed:* no fault is silent, and the error says which of the three it was.

**Taking a change back.** Each structural change is one call, and most have a call that takes them back: a notch by a
notch, a link by its end, a transfer by a transfer. There is no general undo. A spell that was cleaned up has to be
bound again, and gets the same id in a new index. An upgrade and the end of a root can't be taken back. A checkpoint
builds an older state new, without the old objects.

**Where each fact lives.**

- What is registered, and under which address: Spellbook and Binding Pipeline, for as long as the Book lives.
- Which version is active: the index of the spell, in the Binding Pipeline.
- Whether a spell may run: DevOps Control Plane.
- The live objects: Creations, until their scope ends.
- What is broken, and who changed what: DevOps Control Plane. It is gone with the world.
- The history of versions: MutationResearch, while it is active.
- The recorded structure: Crystallizer. It is in memory until somebody flushes a checkpoint.

**What doesn't match yet.** These are known, and none of them gets repaired without the owner's word:

1. A check of a whole Book can freeze later melds of a spell (#392).
2. After some changes, a spell that is affected isn't marked, or isn't told (#385, #386, #387).
3. What a codegen profile denies about conduits and spells can still be done from room code (#338).
4. The README says that every structural change is recorded and reversible, and that a refused operation restores what
   it had moved. Neither holds for every call. What does hold stands above, in "After an error" and "Taking a change
   back".
5. `architecture_and_design/` says that nothing uses the Aetheric Mediator. Today, creating a world and loading a
   record both do. Five more mistakes in the drawings stand on #275.
6. The four places in "Where the borders leak".
7. Three calls go past the line that D4 draws, and the first two do so in a dynamic world as well. `Spellbook.cleanup()`
   takes the bindings from under a root that goes on, and its next meld fails with an internal error. Three public
   methods of `SpellIndex` change the index and nothing else, so two records contradict each other. `disable_meld()`
   does nothing in an automatic world, and doesn't say so (melder_0's answer on #398).
8. The Crystallizer doesn't follow a new link policy, so a checkpoint made afterward doesn't have it.

## 6. Delivery and operation

Melder is a library, so nobody runs it but the people who install it.

- **What it runs on.** Python 3.14 or newer. Older versions aren't supported, on purpose (*published*).
- **What comes along.** pip, 26.3 or later. Melder doesn't use it while it runs. The owner chose the minimum on
  2026-11-09 to keep pip current (#286). It has a price: where another package needs an older pip, the two can't be
  installed together. And on Windows, the README's own `pip install melder` stops when the pip there is older, because
  pip can't replace itself that way (melder_0's answer on #398). *Open:* whether Melder should bring it at all.
- **What is public.** The API reference in `docs/reference/`. *Open:* whether the reference, the exports, the
  underscores and the types agree on it.
- **How long it holds.** Today nothing is promised. A break is announced in the release note under "Breaking change",
  with the way to upgrade, and a renamed call got no alias so far. The roadmap *proposes*: review the contracts by 0.4,
  protect them from 0.5 on, and announce a removal at least one minor series ahead.
- **Releases.** The owner decides each one. They are small, and every file is signed (*published*).
- **Who helps** when something breaks that somebody built on Melder: *open*.
- **Where it goes.** The roadmap is a draft: a stable interface by 0.5, the full runtime and a second license by 1.0,
  then Mojo inside. Compiler and resolution move in 1.2, the backend in 1.4, Nexus in 1.6 and Crystallizer in 1.8, and
  2.0 completes it. MutationResearch has no place in that list yet.

**What could go wrong.**

- **The first Mojo step crosses borders that leak.** The sign: a change in SpellCompiler or Meld needs one in another
  part, too. The answer: each design entry names the border of its part, and the leaks are closed before 1.2.
- **A rule that suits an agent surprises a developer.** The sign: people take a dynamic world for its links, and get
  repair rules that they didn't ask for. The answer is the first question to the owner.
- **The README promises more than there is.** The sign: section 5, "What doesn't match yet". The owner decides, line by
  line, whether the text changes or the code does.

## 7. Verification and continuation

Which kind of promise is proven how comes into `tests_architecture_design.md`, which isn't written yet. Until then, what
stands as "not kept today" comes from the tickets, and the architect hasn't checked the rest against the code.

**Next:**

1. The owner answers the open questions, one at a time, and says which of the recovered lines were meant.
2. Then come the design docs: the two about the whole system, and entries for the parts that the first pieces touch.

**Revision history:**

- 2026-12-24, draft 1, melder_architect: first version, worked back from what exists (#398).
- 2026-12-24, draft 2, melder_architect: what an automatic world really keeps, and pip, after melder_0's answers.
- 2026-12-24, draft 3, melder_architect: what stays after an error, and which changes can be taken back.
