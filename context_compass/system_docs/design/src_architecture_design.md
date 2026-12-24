<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# src_architecture_design.md: the whole system

**Draft, 2026-12-24. The owner hasn't agreed to it yet.** It comes from the HLD (`hld.md`) and the owner's decisions
(`decisions/INDEX.md`). A line with a D-number is a decision. *Proposed* is the architect's. Everything else was
worked back from what exists, and nobody has said yet that it was meant. The names of the parts are those of the
context docs.

## Main parts

"Owns" is the data that only this part writes. An entry stands in `src_components_design.md`.

- **Aether** owns the worlds, the root configuration, and the registry of spell ids that counts for the whole
  process. It leaves everything inside a world to that world. No entry yet.
- **AethericFrame** owns the roots of one world, the addresses that are taken, the mode, the names of the conduits
  and the clusters. It leaves order among changes to the Transaction Admission Plane. No entry yet.
- **Spellbook** owns the spells of one Book, active, parked and borrowed, and its open bind windows. No entry yet.
  The first one is needed for #402.
- **Binding Pipeline** owns the identity of a spell, how it's bound, and which version of an index is active. Its
  entry has what #409, #410 and #411 need.
- **SpellCompiler** owns what each step of its work found out about a spell, and the result of the check. It has a
  draft of its entry.
- **Conduit** owns its child scopes, their pools, its spell spaces and its hooks. No entry yet.
- **ConduitWard** owns the contracts, the rules for links, and who is whose parent. Its entry has what #403, #405,
  #410, #422 and #426 need.
- **Meld** owns the creation context of a spell, and its own lookup caches. No entry yet.
- **Creations** owns the live objects, their order, and the managed pools. Its entry has what #403 needs.
- **DevOps Control Plane** owns what is valid, what owes a check, the incidents and the change records. No entry
  yet.
- **Transaction Admission Plane** owns the open changes of a world and their claims. No entry yet.
- **Aetheric Mediator** owns the claims above the worlds. No entry yet.
- **Crystallizer** owns the profiles, the checkpoints, the crystals and the modules that Melder builds. No entry
  yet.
- **MutationResearch** owns the research sets, the active campaign and the staged parents. No entry yet.
- **Nexus** owns the Rifts, the rooms, the access rules, and what is published about a world. Its entry has the
  access rules of a room (#419, #421, #423, #425).

## Who may use what

This is who uses whom today. It isn't a rule yet. *Proposed:* what isn't listed here needs a change of this list
first.

- **Aether** uses AethericFrame, Aetheric Mediator, Crystallizer, MutationResearch and Nexus.
- **AethericFrame** uses DevOps Control Plane.
- **Spellbook** uses Binding Pipeline, SpellCompiler, DevOps Control Plane, Transaction Admission Plane and Conduit.
  It tells Nexus, Crystallizer and MutationResearch.
- **Binding Pipeline** uses SpellCompiler.
- **SpellCompiler** uses Binding Pipeline, DevOps Control Plane and Meld.
- **Conduit** uses Meld, Creations, ConduitWard, Spellbook, DevOps Control Plane and Transaction Admission Plane.
- **ConduitWard** uses Spellbook, DevOps Control Plane and AethericFrame.
- **Meld** uses SpellCompiler, DevOps Control Plane, Creations and Spellbook.
- **Creations** uses Binding Pipeline.
- **DevOps Control Plane** uses SpellCompiler and Spellbook.
- **Transaction Admission Plane** uses DevOps Control Plane.
- **Aetheric Mediator** uses no other part (D24).
- **Crystallizer** uses Aether, Spellbook, Aetheric Mediator, MutationResearch and Nexus.
- **MutationResearch** uses Crystallizer.
- **Nexus** uses Aether, Conduit, Spellbook, DevOps Control Plane, MutationResearch and Crystallizer.

**Known differences:**

- Four places write another part's data ("Where the borders leak" in `hld.md`, section 3).
- There are circles: Spellbook, SpellCompiler and DevOps Control Plane. SpellCompiler and Binding Pipeline.
  SpellCompiler and Meld. Crystallizer, MutationResearch and Nexus.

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
  part, returns without a word. *Not kept today:* joining a cluster, a hook that fails after a link or a pull, names
  of disposal methods for an object that exists already (#214), and a change of a room's rules that names no set
  (#423).
- **A change is whole before Melder tells anybody about it** (*proposed*, question 1 on #398). Then everybody is
  told, also when one of them fails, and the call raises at its end. The telling ends before the claims of the
  change are released. Broken when a service that fails keeps a bound spell out of its world. *Not kept today:*
  #402.

## Methods and structure

- **Plain,** everywhere. No method was chosen for the whole system.
- **One package,** in Python 3.14 or newer, inside the program that uses it (`hld.md`, section 6).
- **What comes later:** the inside of Melder moves to Mojo, one part after the other (roadmap, a draft). Async comes
  as a kind of conduit of its own (D46). Neither is built yet, and nothing may stand in their way.
