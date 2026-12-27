<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: the whole

- **Signed off:** Not yet. This is a draft.
- **Worked in:** Nothing yet.
- **Comes from:** `hld.md`, draft 10, and `decisions/INDEX.md`.
- **Builds on:** Nothing.

It comes from the HLD (`hld.md`) and the owner's decisions (`decisions/INDEX.md`). A line with a D-number is a
decision. *Proposed* is the architect's. Everything else was worked back from what exists, and nobody has said yet
that it was meant. The names of the parts are those of the context docs.

## Main parts

"Owns" is the data that only this part writes. An entry is a draft in a design patch until the owner has signed it
off, and then it stands in `src_components_design.md`.

- **Aether** owns the worlds, the root configuration, and the registry of spell ids that counts for the whole
  process, as it does by default. It leaves everything inside a world to that world. No entry yet.
- **AethericFrame** owns the roots of one world, the addresses that are taken, the mode, the names of the conduits
  and the clusters. When ids only have to be unique in one world, it has a registry of its own for them (D7). It
  leaves order among changes to the Transaction Admission Plane. Only its clusters have an entry, "ConduitCluster
  Auto-Sharing".
- **Spellbook** owns the spells of one Book, active, parked and borrowed, and its open bind windows. Its entry is
  written out, after its canvas. What a bind tells the others (#402) waits for question 1 on #398.
- **Binding Pipeline** owns the identity of a spell, how it's bound, and the index, which says which version is
  active. Spellbook changes that at a notch. Its entry is written out, after its canvas.
- **SpellCompiler** owns what each step of its work found out about a spell, and the result of the check. It has a
  draft of its entry.
- **Conduit** owns its child scopes, their pools, its spell spaces and its hooks. Its entry is written out, after
  its canvas.
- **ConduitWard** owns the contracts, the rules for links, and who is whose parent. Its policy is set by Conduit and
  Spellbook. Its entry is written out, after its canvas, and so is the one for Ownership Transfer, which is a part
  of it.
- **Meld** owns the creation context of a spell, and its own lookup caches. Its entry is written out, after its
  canvas.
- **Creations** owns the live objects, their order, and the managed pools. Its entry is written out, after its
  canvas.
- **DevOps Control Plane** owns the verdicts, the incidents and the change records. The marks that make a meld check
  stand on the spell, on what was compiled for it, and on the Book. No entry yet.
- **Transaction Admission Plane** owns the open changes of a world and their claims. No entry yet.
- **Aetheric Mediator** owns the claims above the worlds. No entry yet.
- **Crystallizer** owns the profiles, the checkpoints, the crystals and the modules that Melder builds. No entry
  yet.
- **MutationResearch** owns the research sets, the active campaign and the staged parents. No entry yet.
- **Nexus** owns the Rifts, the rooms, the access rules, and what is published about a world. Its entry has the
  access rules of a room (#419, #421, #423, #425).

## Who may use what

This is who uses whom today, as melder_design_eng read it in the source at commit 95febb9be (#398). It isn't a rule
yet. *Proposed:* what isn't listed here needs a change of this list first.

- **Aether** uses AethericFrame, Aetheric Mediator, Conduit, ConduitWard, Creations, DevOps Control Plane,
  Transaction Admission Plane, Crystallizer, MutationResearch and Nexus.
- **AethericFrame** uses Aether, Spellbook, Binding Pipeline, Conduit, Creations, DevOps Control Plane, Transaction
  Admission Plane and Crystallizer.
- **Spellbook** uses Aether, AethericFrame, Binding Pipeline, SpellCompiler, Conduit, ConduitWard, Meld, DevOps
  Control Plane and Transaction Admission Plane. It tells Nexus, Crystallizer and MutationResearch.
- **Binding Pipeline** uses Spellbook, SpellCompiler, Meld, Creations and DevOps Control Plane.
- **SpellCompiler** uses Aether, Spellbook, Binding Pipeline, Meld, Creations, DevOps Control Plane and Nexus.
- **Conduit** uses AethericFrame, Spellbook, Binding Pipeline, SpellCompiler, ConduitWard, Meld, Creations, DevOps
  Control Plane, Transaction Admission Plane, Crystallizer and Nexus.
- **ConduitWard** uses Aether, AethericFrame, Spellbook, Binding Pipeline, SpellCompiler, Conduit, Meld, Creations,
  DevOps Control Plane and Crystallizer.
- **Meld** uses Aether, AethericFrame, Spellbook, Binding Pipeline, SpellCompiler, Creations and DevOps Control
  Plane.
- **Creations** uses Binding Pipeline and Conduit.
- **DevOps Control Plane** uses AethericFrame, Spellbook, Binding Pipeline, SpellCompiler and Transaction Admission
  Plane.
- **Transaction Admission Plane** uses DevOps Control Plane.
- **Aetheric Mediator** uses no other part (D24).
- **Crystallizer** uses Aether, AethericFrame, Aetheric Mediator, Spellbook, Binding Pipeline, SpellCompiler,
  Conduit, ConduitWard, MutationResearch and Nexus.
- **MutationResearch** uses Aether, AethericFrame, Binding Pipeline, DevOps Control Plane and Crystallizer.
- **Nexus** uses Aether, AethericFrame, Spellbook, Binding Pipeline, SpellCompiler, Conduit, ConduitWard, DevOps
  Control Plane, MutationResearch and Crystallizer.

**Known differences:**

- Ten places write another part's data ("Where the borders leak" in `hld.md`, section 3).
- Every part except the Aetheric Mediator is in one circle: its uses lead back to it. So this list is a record, and
  no order yet. *Open:* which of these uses should go. That belongs to the talk about the core and the services
  (question 5 on #398), and to the roadmap's steps to another language.

## What holds everywhere

Each with how somebody would see it broken.

- **The structure is right, and never stuck** (D1). Broken when two records contradict each other, or a call waits
  without an end. *Not kept today:* #392, #402 and #404.
- **Fixing one spell never stops the others** (D17). Broken when a meld waits for a spell that it doesn't need.
- **The meld path stays as it is** (D18). Broken when a warm meld gets slower than in the version before, measured
  with the old version run twice as the control.
- **An object ends with the scope that built it** (D11). Broken when a scope has ended and a stored object's
  disposal method hasn't run. *Not kept today:* #403.
- **Nothing in an automatic world's Book changes after conjure** (D4). Broken when a call changes what it has bound,
  what is active, what it shares or what it owns.
- **The rules are the same for agents and for a person's program** (D32).
- **A person or an agent hears about every fault** (*proposed*). Broken when a call that did nothing, or only a
  part, returns without a word. *Not kept today:* joining a cluster, a transfer that passes over a borrower or a
  dependency, ending only the children of a conduit, a hook that fails after a link or a pull, names of disposal
  methods for an object that exists already and for a function (#460), and a change of a room's rules that names no
  set (#423).
- **A change is whole before Melder tells anybody about it** (*proposed*, question 1 on #398). Then everybody is
  told, also when one of them fails, and the call raises at its end. The telling ends before the claims of the
  change are released. Broken when a service that fails keeps a bound spell out of its world. *Not kept today:*
  #402.

- **Safe from many threads, everywhere** (the owner, 2026-12-27, D62). The whole runtime is built for free
  threading. Each part's design says what callers on several threads may count on.
- **Cleanup is required in everything, and releases references** (the owner, 2026-12-25 and 2026-12-27, D57 and
  D64). It's a design philosophy of Melder. Every part ends what it holds when its scope ends: once, in a fixed
  order, children before their parent and the logger last. It releases every reference that it holds, and nothing is
  left to the garbage collector. What a part only borrows, it lets go of, and doesn't end. Cleaning up is a
  responsibility, and each one has one owner: each part's design says who is responsible for ending it, what it
  holds, and in which order. A class that holds something gets its cleanup in the design when a change adds or
  alters it (#467). Broken when a scope has ended, and something that it held is still alive or can still be
  reached.
- **How cleanup is used** (D57, D64). It's a responsibility of whatever holds a reference: to release it, and to end
  what it owns. Its one owner calls it, when the owner's scope ends or the thing is removed. A borrower never ends
  what it borrowed. What a thing owns ends first, then it releases its own references, and the logger goes last. A
  second cleanup does nothing. Nothing uses the thing afterward, and a call that needs it raises. Two threads that
  end the same conduit, Book or spell space are safe (*proposed*).

## Methods and structure

- **For the whole system** (the owner, 2026-12-26 and 2026-12-27, D59, D61 and D63):
  `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`.
  The reasons, and what would change each, stand in `hld.md`, section 4, "Architecture and methods". Everything
  else is plain.
- **The code follows the project's Python rules** (the owner, 2026-12-25, #467): cleanup, constructor and ownership,
  docstrings and comments, type hints, what is never used, errors and logging, and tests. They stand in the rules of
  the Python developer's role, and on a page of the project's rules that every role reads. A design leaves room for
  them.
- **One package** with one release, and the three services in it (D58). It runs in Python 3.14 or newer, inside the
  program that uses it (`hld.md`, section 6).
- **What comes later:** the inside of Melder moves to another language, one part after the other. The roadmap, a
  draft, names Mojo, and the owner hasn't decided between Mojo and Rust (2026-12-26). Async comes as a kind of
  conduit of its own (D46). Neither is built yet, and nothing may stand in their way.
