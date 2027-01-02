<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# src_architecture_design.md: the whole system

**Read this first: most of this document is a draft, and a draft is not the design** (D102). Only signed lines
count: those of the "Signed off" line below, a line that names a decision (D number), or one marked *signed* with its
ticket, and not marked *recovered*. Everything else says what the code appears to do today, or what somebody proposes.
Don't build from it, check a plan against it, change code to match it, write a test that locks it in, or give it as
the reason for anything. Ask `melder_architect`; a promise goes to the owner.

**Signed off:** where Melder stores things, by the owner on 2026-12-28 (#488), and what a checkpoint holds, on
2026-12-29 (#512), and what a load does over a live world, the same day (#499). Built in Melder 0.2.8359.
Everything else is a draft unless a line says otherwise.

How to read it: *recovered* means worked back from the code, by reading it or by running it; nobody has
said it was meant. *Not kept* says where the code breaks a line. Ids such as B2 or K13 are rows of the bug report,
`system_docs/patches/active/663_whole_design/bug_report.md`. Each part has its entry in `src_components_design.md`,
and its longer draft, with the evidence, in `system_docs/patches/active/663_whole_design/`.

## Main parts

The names are those of the context docs. A group is one of `hld.md`, section 3, or "Supporting".

**Registering, checking and building**
- **Binding Pipeline (Bind, Spell, SpellIndex):** identity, address and versions of a spell (*recovered*, read)
- **DI Descriptors and Contract Sockets:** `SpellMap` and `SpellContract`, what a parameter asks for (*recovered*, read)
- **Spellbook Core (Binding and Conjure):** one Book's spells, its bind windows, its one root (*recovered*, read)
- **Spellbook Configuration and System State:** a Book's settings and hooks, set before its root (*recovered*, read)
- **SpellCompiler and Validation Pipeline:** what a spell needs, its check, its build plan (*recovered*, read)
- **Meld Resolution Runtime:** the only way from a spell to an object: may it run, build or find (*recovered*, read)
- **Creations and SpellSpace:** the live objects of each scope, their order, spell spaces (*recovered*, read)
- **Managed Spell Pools (ManagedSpellQuantity, ReleaseManagedSpell, ManagedSpellLease):**
  the idle objects of each managed spell, lent and given back (*recovered*, read)
- **Conduit Runtime (Normal and Lesser):** scopes, their gates, pool and hooks, and the public door (*recovered*, read)
- **ConduitWard and Contracts:** who may borrow which spell: links, loans, blocks, transfers (*recovered*, read)
- **ConduitCluster Auto-Sharing:** clusters, what members share, the leader's store (*recovered*, read)

**The worlds**
- **Aether Singleton (Global Runtime):** the process's one root: worlds, spell ids, services (*recovered*, read)
- **AethericFrame Services:** one world: its mode, roots, names, taken addresses, clusters (*recovered*, read)

**Order among changes, and what is known about them**
- **Transaction Admission Plane (Scope Acquisition):** a world's open changes and their claims (*recovered*, read)
- **DevOps Control Plane:** a world's verdicts, owed checks, incidents, change records, gates (*recovered*, read)
- **DevOps Information Strategies:** read-only questions about what DevOps has registered (*recovered*, read)
- **Aetheric Mediator Plane:** claims above the worlds, for making a world and loading a record (*recovered*, read)

**The services on top**
- **Crystallizer Root, Persistence Record, And Module-World Surfaces:** a dynamic world's record, checkpoints and
  saved pieces, the rebuild, and modules built from saved text (*recovered*, read)
- **MutationResearch:** a history of versions, in lanes and compositions; it changes no world (*recovered*, read)
- **AR Runtime Surface (Nexus, Rift, RiftSpace):** Nexus's settings, the rooms, the worlds it made (*recovered*, read)
- **Nexus Descriptor And ACL Managers:** what worlds show to rooms, and the access rules over it (*recovered*, read)
- **RiftSpace Workstation And Command Surface:** a room's commands, its workstation and its events (*recovered*, read)
- **Codegen Internal Engine:** checking and running the code of a codegen room (*recovered*, read)
- **Rift-Backed Frame Viewer Surface:** how a room is read; the context docs hold it in AR Runtime Surface
  (*recovered*, read)

**Supporting**
- **Public API and Runtime Guardrails:** the package root, its exports, the checks at import (*recovered*, read)
- **Packaged Hardcopy Documents And Public Helper Exports:** documents and helpers that ship (*recovered*, read)
- **Packaged Agent Skill:** the pages in the package that tell an agent how to use Melder (*recovered*, read)
- **Logging and Initialization Helpers:** logging to what the program gave, and the ids of objects (*recovered*, read)
- **Spell Examination Profiles:** what reflection says of a candidate or a bound spell (*recovered*, read)
- **PhaseScheduler and UnitOfWork Orchestration:** the steps of conjures, checks and loads, their workers
  (*recovered*, read)
- **String Enum Value and Persistence Compatibility,** with Enum Names and Recorded Terminal Intent: choices are
  plain text, and old records stay readable (*recovered*, read)
- **Utilities:** the cleanup base, locks, pools, weak containers, helpers and error types (*recovered*, read)
- **Build Assets:** tables built from the source: Melder's own classes, class notes, documents (*recovered*, read)
- **Storage Folders** says where everything that Melder stores lies. It uses nothing else of Melder, so code that
  runs at import can use it. Each part keeps its own saving, loading and cleanup. (signed, #488)

## Who may use what

Every part that saves or loads asks Storage Folders for its folder, for both. No part works out a folder itself.
(signed, #488)

**Who uses whom today** (*recovered*, read). "Uses" is an import, a call or a held reference, not what is allowed.
In the table, Compiler is SpellCompiler, Ward ConduitWard, Cluster ConduitCluster Auto-Sharing, Frame AethericFrame,
and Research MutationResearch. The services are the Crystallizer, Research and Nexus. Supporting parts are left out.

| Part | Uses |
| --- | --- |
| Binding | Compiler, Spellbook, Meld, Creations, Ward, Aether, DevOps |
| Spellbook | Binding, Compiler, Conduit, Ward, Cluster, Meld, Aether, Frame, DevOps, Admission; reports to the services |
| Compiler | Binding, Spellbook, Meld, Creations, Aether, Frame, DevOps, Nexus |
| Meld | Compiler, Creations, Spellbook, Binding, Aether, Frame, DevOps |
| Creations | Binding, Conduit, Meld, Aether |
| Conduit | Meld, Creations, Ward, Cluster, Spellbook, Binding, Compiler, Frame, DevOps, Admission, the services |
| Ward | Spellbook, Binding, Conduit, Creations, Compiler, Meld, Cluster, Aether, Frame, DevOps, Admission, Crystallizer, Nexus |
| Cluster | Conduit, Ward, Creations, Binding, Frame, DevOps, Admission, Crystallizer |
| Aether | Frame, Conduit, Ward, Creations, Binding, Spellbook, Compiler, DevOps, Admission, Mediator, the services |
| Frame | Aether, Conduit, Ward, Cluster, Spellbook, Binding, Creations, DevOps, Admission, Crystallizer |
| Admission | DevOps, Aether (its load gate) |
| DevOps | Compiler, Spellbook, Binding, Conduit, Frame, Admission |
| Mediator | nothing of Melder but utilities |
| Crystallizer | Aether, Frame, Spellbook, Binding, Compiler, Conduit, Ward, Cluster, Admission, Mediator, Research, Nexus |
| Research | Crystallizer, Aether, Frame, Binding, DevOps |
| Nexus | Aether, Frame, Spellbook, Binding, Compiler, Conduit, Ward, Cluster, DevOps, Crystallizer, Research |

All but the Mediator are in one circle of uses (*recovered*, read). Which uses should go is open (#321).

**Forbidden by a signed decision**
- The Mediator doesn't depend on the Aether (D24). Kept.
- Each fact belongs to one part, which alone changes it (D59). *Not kept:* see below.
- The Crystallizer builds a world by the normal public calls, with no special loader; only configurations are loaded
  directly (D29). *Not kept:* a load also calls private methods of the Aether, Spellbook, Binding Pipeline, Conduit,
  ConduitWard and the clusters' directory (*recovered*, read).
- MutationResearch answers from what the Crystallizer holds, and doesn't act (D41).
- Nexus makes a world through a Spellbook, and hands out a conduit, never the frame (D44). *Not kept:* N5.
- Only Melder changes a SpellIndex (D55). *Not built:* anybody can call the index's own methods (#465).
- Melder takes none of the user's own modules into its care, and replaces none (D42). *Not kept:* F20.
- `cleanup_spell` doesn't go through admission (D23).
- Agents reach incidents through their room; the Conduit gets no public way to them (D27).
- No link, loan or transfer goes from one world to another (the owner, 2026-11-07, epic
  `spellframe_hides_the_concrete_class`). *Not kept:* a sharing cluster (K13).

**Published, no decision:** sharing is a pull: the borrower asks and names the owner (*recovered*, read).

**Who writes another part's data** (against D59; *recovered*, read; no ticket). Nine of the ten places in `hld.md`,
section 3, still hold; Nexus no longer writes into a Spellbook (since 0.2.8352). SpellCompiler writes marks on
spells too (place 8). Not in that list:
- ConduitWard, Spellbook, a load and a graft set lending rules on spells and indexes; a load and a graft also add
  to which classes an index has served.
- A notch parks and reactivates the borrowed copies in the borrowers' Books.
- A cluster binds and unbinds each member's view of its store, and the cluster directory writes a cluster's count
  of elections under way.
- SpellCompiler writes what a spell depends on, and its compiled code takes idle objects out of a managed pool.
- A conduit and a spell space write each other's records of open spaces.

## What holds everywhere

### Where Melder stores things

**No program has an ID** (D67)
- No program claims anything, and none is refused because another one runs.
- What a program saves lies under its profile, which it can name today. Unnamed, it's `default`.
- Programs that share a profile share its folder and its checkpoint limit, and a formation saved under a name
  replaces one of that name. Laying programs out over profiles is the user's job.
- All projects of a user share the profiles, `default` among them. A start under a named profile works.
- A start that loads the newest checkpoint of a shared profile gets the newest save of any
  program in it. When it can't build that, it stops with an error that says to name a profile or to set
  `MELDER_HOME`.
- A class from the file that was started is built again when a program of that file name runs, and the class is
  there. Where there is no file, as in a notebook, the class name alone counts. Otherwise the load names both
  programs, says to name a profile or to set `MELDER_HOME`, and builds nothing (D76, D77).
- A worker process counts as the program that started it.

**The folders**
- Melder writes nothing inside its installed package (D66).

| System | Can be made again | Saved by people |
| --- | --- | --- |
| Linux | `melder` under `$XDG_CACHE_HOME`, or `~/.cache` | `melder` under `$XDG_DATA_HOME`, or `~/.local/share` |
| macOS | `~/Library/Caches/melder` | `~/Library/Application Support/melder` |
| Windows | `%LOCALAPPDATA%\melder\Cache` | `%LOCALAPPDATA%\melder\Data` |

- One environment variable, `MELDER_HOME`, holds one absolute path and moves both.
- **The cache** (D66): a folder for each version of Melder, and in it one for each installed copy, named by a short
  hash of the folder that the package is installed in.
- **What people saved:** in the data folder, one folder for all versions of Melder, with a folder for each profile.
  So an upgrade, a new environment or a moved project still finds it.
- A program can also set the folder on the Aether's configuration, before its first world. What's written while
  `melder` is imported follows `MELDER_HOME` only.
- A relative `MELDER_HOME` lets the import go on without its cache. The first world raises, and names it.
- A world's own setting for a cache folder names a folder inside Melder's cache folder.
- While a world exists, both folders stay where they are.
- `Aether().storage_folders` shows both folders, and `AetherConfiguration.with_melder_home(path)` is the
  configuration's setting for them.

**What can be made again**
- A version that finds no folder of its own makes it, and deletes the folders of older versions (D66). It never
  deletes a newer one. Two processes may do this at once, and neither fails. What can't be deleted is left for
  the next time.
- Several processes may write the same build plan file. Each writes it whole, at the end of a conjure or a meld, so
  the last one wins. What the file loses is built again (*recovered*; read, not run).
- Anything there may be deleted at any time, also while a program runs. Melder makes it again.
- A program that still runs an older version loses its caches when a newer version first runs on the
  machine, and makes them again.
- There are at most 100 saved build plans in a folder. The one saved longest ago goes first (#509).

**What people saved**
- Melder moves and converts nothing that was saved (D69). A load refuses a format version that it can't read, as
  it does today.
- A new version of Melder deletes nothing that was saved.
- Only a call made for it deletes a checkpoint or a formation, and the limit that checkpoints have already.
- **Each checkpoint holds the whole world** (D70), and a load needs no other file. Checkpoints of older versions
  hold only what changed, and load as before, with those before them in their line.
- The limit, or a deleted file, takes only that one checkpoint.
- What two checkpoints share in memory has one owner, and ending one checkpoint leaves it whole for the others.

**When a folder can't be written**
- The caches are skipped, and Melder runs on (*recovered*).
- Saving a checkpoint or a formation raises, and names the folder and `MELDER_HOME`.
- An automatic checkpoint that can't be written doesn't fail the change that set it off. The failure is logged.
  Melder's logging is off by default, so only a program that switched it on sees it.

**Also**
- Melder needs no other package, so it works these folders out itself (D49, D66).
- The loader at import closes every file that it opens (D64).
- **Cleanup** (D57, D64): on disk, the version folders are removed by the new place, the build plans above the limit
  by Spellbook's cache, and checkpoints and formations by the Crystallizer.

*Not kept today:* A14, A23 and F10; and D70's whole checkpoints (P24, P28). All *recovered*, run.

### Loading what was saved

A load never builds over something that is there. When anything that it brings is taken (a frame, conduit or
cluster of that name, a bound class or address, a module with other code), or it brings a Nexus or a
MutationResearch and one is active, it refuses, names each of them, and builds nothing. What is free loads, also
a saved conduit into a live frame. A load that fails takes back all that it has built, and ends nothing else.
(D73)

*Not kept today:* when a program has given the Aether no settings, the saved ones stay after a failed load
(#520). Also P27 and P34 (*recovered*, run).

### What Melder is
- What has to be right is the structure that Melder records, not the objects that come out of it. A defect is
  structure recorded wrong or left stuck. The user's own objects aren't policed (D1).
- Melder doesn't manage agents. When their changes collide they settle it, and Melder says what is broken (D2).
- A person's program lives by the same rules as an agent. There is no second set (D32).

### Kinds of world
- A world is automatic or dynamic. The first conjure settles which, and every later one inherits it (D3). *Not kept:*
  A6. A conjure that fails settles it too (*recovered*, run; S9).
- In an automatic world, what a Book has bound, made active, shared and owns stays after conjure. It needs no later
  check and has no gates. Roots still come and go. Whether the promise is the Book's or the world's is open (D4).
- Conjure refuses a broken graph in both kinds, and raises its report (D5). *Not kept:* B6, B36.
- Only a dynamic world is recorded (D28) or has incidents (D25).

### What a change leaves when it fails
- A late bind that fails its check stays bound and broken, and the call raises. In a window of binds or a scan, what
  was bound before stays (D13). *Not kept:* B20, B22, B25, S7.
- A notch to a version that fails its check stands. The call raises and names the version to go back to (D14). *Not
  kept:* B22.
- Every broken spell has an incident. What is broken because of another points to that one's (D25). *Not kept:* B22,
  B25.
- A change marks the spell, and the next meld reads the mark (D35). *Not kept:* B1, B20.
- A change that research can't record is finished, and then raises (D78). *Not kept:* B20, R1, R2. For the other
  services, see question 1.
- A transfer that fails halfway takes back what it can, and the error and an incident say what it couldn't (D16). One
  that meets a taken place (D71), would leave a lent managed object behind (D74), or can't keep a borrower's share
  (D86) changes nothing. *Not kept:* K5, K14.
- A call that Melder refuses raises to its caller. Some failures are only logged or passed over (*recovered*, run;
  A1, K3, S10, F50).

### What one change holds up
- Fixing one spell never stops the others (D17). A notch also holds new melds of other spells on the conduits that
  it pauses (*recovered*, run; B12).
- A spell's plan is replaced through that spell's creation gate: close, drain, replace, open. A meld's own rebuild
  and a notch wait up to 30 seconds. The meld path and its lock stay as they are (D18). *Not kept:* B5 (#410), B27,
  B34, and `invalidate_spell()` skips the gate (S14).
- A check of a whole Book waits at a gate for one second at most, and then raises (D18). *Not kept:* B9.
- A meld that meets a spell in the middle of another thread's bind is refused at once (D19).
- The end of a root waits one second at most for the melds inside, and goes on with a warning (D21). *Not kept:*
  M14; and a cluster's leader waits up to 30 seconds for its members.
- Changes that need different things run side by side (*recovered*, read). On the same thing, a request gets in,
  waits, or is refused with the name of who holds it (D23). It waits 30 seconds unless set, and no meld takes a claim
  (*recovered*, read). *Not kept:* B4, B10, B29, B32.
- While a load runs, a world's creation on another thread waits 30 seconds at most, and is then refused (D37). A
  change that another thread starts waits too, up to its world's limit; `cleanup_spell` and a change that already
  waited aren't held back, and melds go on (*recovered*, run). *Not kept:* B31, and a load into one named world holds
  back only that world's creation.

### Identity
- An identity is one actor on one thread. Above the worlds a claim belongs to an identity. A call inside its own open
  session joins it; another identity gets in only when it names the session (D22).
- Worlds made outside a load are claimed under the Aether's one identity, whatever the thread; the owner kept it so
  (signed, #209). Inside a world a claim belongs to the change that took it (*recovered*, read).
- One record profile is active for the whole process (D40).

### Spell ids and addresses
- A spell's id is the code of what is bound; for an object that exists, its class's code and its data. An installed
  package counts with its version; how it is bound doesn't. The same object registers once (D6). Running Python with
  `-O` changes the ids (*recovered*, read). Two objects that look alike count as one today; whether they should is
  open (#462). *Not kept:* S11, S20.
- An installed package that can't be read stops no bind: a warning names it, and its classes count with an unknown
  version (D82).
- One registry owns the ids, for the process or for each world, as set; the first world settles which (D7). Once
  every world has ended, the next one may settle it anew (*recovered*, run; question 6).
- An address is the spellframe, or else the class name, plus the binding name, without the module. One address has
  one active spell in a world (D84). Upper and lower case don't count (*recovered*, run).
- What is bound under a spellframe or a binding name is reached that way, never by its class (D8). A class annotation
  gets that class, or a version of it (D53). What is unclear is refused, and what is missing waits (D9), also a
  `SpellContract` without a provider (D83). *Not kept:* B23, M2, M5, M17, M20.

### Borrowing and versions
- Who borrows an index follows the lender's active version; who borrows a spell id keeps that version. At a notch the
  borrowers move in the same step, and each checks at its own meld (D33). *Not kept:* after a load (K19).
- Every version of an index is bound as its first was (D10), and an index has an active one (D56). *Not kept:* K10
  (`remove_from_spell_index`), P24.
- A borrower holds every part that it builds with (D99). What it built and keeps stays usable after a loan ends (D98).
  *Not kept:* K11, K12, K17.
- When sharing leaves a request that names no binding with two providers, its next meld raises (D96).
- A transfer that keeps the shares moves them to the new owner, or is refused (D86). A cluster lends from the new
  owner when it's a member, and else no longer (D87). *Not kept:* K14.

### Cleanup and ownership
- What a part holds ends with its scope: once, in a fixed order, children before their parent, and nothing is left to
  the garbage collector (D57). *Not kept* in many places, such as A11, K22, M9 and M13.
- Whatever holds a reference releases it, also a borrowed one, which it doesn't end. Each thing to be ended has one
  owner. Each design says who owns what, when and how it is released, and what a later call does (D64). *Not kept:*
  A13, S1, S2.
- Cleaning up a spell disposes nothing that it built. An object belongs to the scope that built it (D11).
- A disposal method that a bind names is called, whatever was bound (D54). *Not built:* only a class gets it (#460,
  M18).
- `rift.cleanup()` and `cluster.cleanup()` do the whole job of removing them (D79). *Not kept:* N9.
- A second cleanup of the same use does nothing, but a cleanup or a call through a reference kept past a scope's end
  can reach the scope's next user and end that scope (*recovered*, run; M16, F54). A call on something ended raises,
  sometimes with an internal error.
- The end of a conduit or a spell space runs every step and raises the disposal failures together;
  `cleanup_lesser_conduits()` and the end of a world or of the Aether only log them (*recovered*, run; A1).
- `with` ends a conduit, and a spell space from `enter_spellspace()`. On a Book, the Aether or a world it only holds
  a lock (*recovered*, read).
- The Aether's end releases the compiled plans that the process cached (D64, #492), but not every cache (*recovered*,
  read; A21, P17).

### Threads
- The whole runtime is safe to use from many threads (D62). *Not kept:* #410, #516, #593, and many rows of the bug
  report, such as A22, B1, B2, F1 and F2.
- Each value that changes has one part that owns it. Each part says whether it is for one thread only, one object on
  each thread, or one object for all of them (D63).
- Work that runs side by side has a parent that waits for it (D61). Two places don't wait to the end: the end of a
  root, which gives its melds one second (D21), and a step of a conjure or a load past its time limit, whose piece
  may still run (*recovered*, read).
- Melder starts threads of its own only for a conjure and for a load (*recovered*, read).
- Code in a codegen room may start threads, and nobody waits for them (*recovered*, run).

### The package and the process
- Melder needs Python 3.14 or newer and no other package (D49). *Not kept:* it still requires pip (#407, A10).
- The core and the services are one package with one release (D58). The services are set up in one order: Aether,
  Crystallizer, MutationResearch, Nexus, then the worlds (D39). The order of restoring and ending is open (#321).
- Nothing public is promised to stay until the interface is stable, after 0.4 (D60).
- Async comes later, as a kind of conduit; until then nothing in the design may stand in its way (D46).

### Errors, logging and incidents
- An error says what failed, why, and how to fix it; new and changed code is held to that (*recovered*, read).
- Logging is off until a program switches it on, so what is only logged goes unseen (*recovered*, read). A program's
  logger that raises can leave a call half done (*recovered*, run; A11, A12).
- In a dynamic world Melder opens and closes incidents itself, and keeps each world's last 256 changes and last 256
  closed incidents in memory. Agents reach them through a room (D25 to D27). *Not built in full* (D26).

### Rooms
- A room is a container of policies and features, and the user decides how tools work with it (D51). The kind of room
  says how much an agent may change (D52). Agents reach DevOps through their room (D27).
- A room reaches only the worlds that it's linked to, through every call (signed, #428 and #615). *Not kept:* F15,
  F16, F29, F35, F43.
- A room runs a target's code, and a script, without holding its command lock or its workstation's lock (signed,
  #274). Where agent code still runs under a lock is open (#323).
- Access rules bind what is asked of a room. A meld that the program makes itself meets none (*recovered*, read).
- A room's end undoes nothing that was done through it inside a world. A world that Nexus made may end with its last
  room, and takes all of it along (*recovered*, run).
- Code that a room made keeps that room's limits when a saved world is loaded (D103). *Not built:* F5.
- A room is no sandbox, and Melder is no protection against hostile code (*recovered*, read; published).

### What is recorded
- While the Crystallizer is off, nothing is different: it only listens (D38). Only a dynamic world is recorded (D28).
- A saved record is code, and has to be kept as safe as code (signed, #660).
- A saved world belongs to the Python series that saved it (signed, #625).

## Methods and structure

As `hld.md`, section 4, "Architecture and methods" (D59, D61, D63). The exceptions stand at their parts:
the end of a root (D21), and a step of a conjure or a load past its time limit.

- `contracts/a_package_for_others`: others install, call and extend Melder (D59).
- `principles/information_hiding`: each part hides how it works, and promises what others may use (D59).
- `deployment/modular_monolith`: one release; each fact belongs to one part, which alone changes it (D59).
- `domain/responsibility_driven`: each decision has one owner that has the facts (D61).
- `concurrency/structured_concurrency`: work side by side has a parent that waits for it (D61).
- `concurrency`, the free-threading page: each part says how many threads may use it, and how (D63).

## Open questions

What the owner and the team still have to work out, sorted by part (the owner, 2026-12-25). Until a question is
answered, everything stays as it is today. Its answer then goes into the design patch of the part, and the question
goes. The owner answers them, unless it says something else. A number after "canvas" is from the canvas of that
part.

### Open questions: the whole

1. **When a step fails after a change has happened, does the call raise, and does the error say what stands?** Case:
   recording's walk raises during a bind, and the class is bound but not recorded (P9); a borrow commits, the check of
   it can't get in, and the error says nothing of the loan (B15). For research the answer is yes (D78). *Proposed:*
   the same everywhere: raise, and say what is done and what is missing.
2. **How far does "nothing changes in an automatic world" reach?** Case: a second Book conjures a root in a live
   automatic world, and today it can (D4). *Proposed:* to each Spellbook. The world can still gain and lose roots.
3. **May a meld that is about to build a `unique` look up its owner once more under the lock?** Case: a conduit melds
   a spell while it is being transferred there, and a second object appears that nobody closes (#410, D18; run on
   0.2.8346). *Proposed:* yes, once its cost is measured. An index move needs no pause.
4. **Must a room's stated limits hold against the code that it runs?** Case: under `safe`, code in a codegen room
   can import any module (F15). See #338, #344 and #345. *Proposed:* yes. What a profile or a rule says it stops, it
   stops, and a way around it is a defect with a ticket. Beyond that a room is no sandbox.
5. **Which service may call which, and what may one agent change for all the others in a process?** Case: one agent
   switches the active record profile, and another agent's changes are recorded there from then on (D40, D22; #315,
   #317, #319). *Proposed:* a talk of its own, on #321. Until then the design promises nothing more.
6. **After every world has ended, may the next one settle the spell-id setting anew?** Case: a program ends its only
   world, installs per-world ids and makes a new world, and that takes effect, although D7 says that the first world
   born settles it. *Proposed:* keep it: the first world born while none exists settles it, and D7 says so.
7. **What may an agent see and do in a room, and what holds it back?** (#338, #344, #345) That is a talk of its own.

### Open questions: Foundations

1. **Is what a program hands to Melder still the program's?** Case: a logger at `ERROR` or `DEBUG` is set to `INFO`,
   and the Aether ends a settings object that the program made, as a world ends a shared Spellbook configuration that
   the program made (run). D57 already says that a borrowed logger isn't ended. *Proposed:* yes: Melder ends none of
   them, and leaves a logger's level as it is.
2. **May a program's logger make Melder's calls fail?** Case: a log handler of the program's own raises when it
   can't write. `root.cleanup()` raises, nothing in the root is disposed, and the root stays registered; `link()`
   raises although the link is made (run). Python's own handlers catch their errors. *Proposed:* no. Melder catches
   what the logger raises, says so once as a Python warning, and goes on (D57).
3. **Should the end of a world or of the Aether raise what failed?** Case: a pool's `close` raises at shutdown, and
   `Aether().cleanup()` returns as usual; with logging off nothing shows it (run). `root.cleanup()` raises the same
   failure. *Proposed:* yes: end everything, then raise the failures together (D57).
4. **Should a second `Aether().cleanup()` wait for the first?** Case: two threads shut down, and the second returns
   while disposals still run, so the program may exit (run). *Proposed:* yes, it waits until the first is done.
5. **Which calls of a found world and of the Aether are public?** Case: the guide ends a world with
   `md.Aether().find_frame("ops").cleanup()`, and a load's error names `.conduit_cloud.delete_cluster(...)`. The
   world object also registers roots, claims addresses and hands out its gates, and the Aether's load calls hold back
   other threads' binds. *Proposed:* of a world, `cleanup`, `conduit_cloud` and `shared_spellbook_configuration`.
   The load calls are Melder's own, and nothing is promised about the world's settings class on the root.
6. **What else belongs on the root, and which utilities are public?** Case: the type of the incident records that an
   agent gets isn't on the root, nor is the error that `flush_checkpoint` raises. The utilities epic of 2026-07-19
   recommends exporting the lock guard, switches, weak containers, helpers and all 11 error types, and a note of
   2026-08-01 calls that the owner's ruling. *Proposed:* the errors that public calls raise and the records that they
   return join the root, and no other utility does, nor the empty and cancellation errors. This changes the ruling.
7. **What does `ProtocolCrafter` promise?** Case: removing `IOld` also removes the constant, the function and the
   next class's decorator after it. A `tuple[int, ...]` comes out as `Tuple[int, '...']`, and an int-enum default
   gives code that doesn't parse (run). *Proposed:* it removes only that protocol, and what it writes parses and says
   what the source says. Each of these is a defect with a ticket.
8. **What must a program's channel logger offer?** Case: a logger with the five levels, `setLevel` and `mask_log` is
   refused, because Melder asks for 56 members, 17 of them private names (run), and calls only a few of them.
   *Proposed:* ask for what Melder calls, and publish that shape; a Book, Nexus or a Rift refuses anything else, as
   the other ways in do. #313 waits for another system's logger, so this may move.

### Open questions: Binding Pipeline

1. **What do people and agents want to do with objects that exist already?** The owner wants that worked out first
   (2026-12-25). Somebody who has ten of them, and wants to meld them, should have a way to do that. Today, that
   works under ten names, as long as their data differs. The next two points are parts of it, and so is the purge
   under Creations. What was thought about it before stands on #214.
2. **Does Melder still know a thing once it has changed?** (canvas 10, #409) The data of a living object changes
   after its bind, or a value in a class that is bound. Today, Melder then doesn't know it any more.
   `check_if_bound` says no, `ensure_bound` raises, and under another name the same object becomes a second spell.
   *Proposed:* whoever asks with an object is asked first whether this very object is bound, and only then by its
   data. Its id stays the one from its bind. Parked with question 3 by the owner on 2026-12-28 (#462).
3. **What tells two objects apart that look alike, such as two queues?** (canvas 7, #462) *Proposed:* for an object
   that exists already, the name under which it's bound joins its id. A class and a function keep their code as
   their id. It makes an exception from D6, by which the way something is bound isn't part of the id. Parked by the
   owner on 2026-12-28: not decided (#462).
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
7. **Binding Pipeline: may functions go unchecked under a Protocol, against the signed line that what is bound under
   one has all its public members?** A factory bound under `Greeter` returns 7, and the class that asks for a
   `Greeter` is given 7 (run). Data that a Protocol only annotates isn't checked either. *Proposed:* yes, and the
   signed line is changed to say it: a function under a Protocol is only grouped, and a class or object is checked
   for the members that the Protocol defines.
8. **Descriptors: what does a payload promise?** `SpellMap(Db, override={"url": "b"})` on a `unique` `Db` that was
   built before hands over that `Db` without a word (run). `SpellMap(Repo, override=["mine"])` fails with "multiple
   values for argument 'db'", while `meld(Repo, override=["mine"])` gives "mine" to `db` (run). *Proposed:* a
   payload counts only when the provider is built for that consumer, and the design and the guide say so; one given
   by position takes the place of what Melder would fill, as the meld's own does.
9. **Profiles: what may people count on from `detailed`?** `bind(..., profile="detailed")` keeps members, docstrings
   and source text on the spell, and reads every attribute of a class: a descriptor that raises fails the bind, which
   `general` doesn't (run). *Proposed:* the design promises the two names, that a profile changes neither the id nor
   how the spell is built, and that only `detailed` runs a class's descriptors at a bind.

### Open questions: Spellbook

1. **May somebody end a Book while its root still lives?** (canvas 1) *Proposed:* no. It's refused, and the error
   names the end of the root, which ends both. A Book that hasn't conjured can be ended as today.
   Kept for later by the owner (2026-12-28).
2. **How does a spell that is in use get another permission?** (canvas 11) *Proposed:* like every other setting of a
   binding: somebody cleans it up, and binds it again. After the bind, its fields can only be read. That must not
   touch what a warm meld reads (D18).
3. **Does the setting `disposal` go?** (canvas 3 and 15) It does nothing today. *Proposed:* yes, and so do the two
   arguments of `configure_aether_frame`. The names of the methods say everything, and no reason for the switch was
   found. It's a breaking change, so it goes with question 3 on #398, from when on people can count on what is
   public.
4. **Does `with book:` go?** (canvas 8) Today, it only holds a lock. *Proposed:* yes, because everybody expects
   something else from it. `with book.conjure() as root:` does that.
5. **What does a lookup that finds nothing do, in the whole library?** (canvas 6) Of the Book's seven, four give
   back `None` and three raise. Kept for later by the owner (2026-12-28).
6. **Spellbook: should an aborted bind window still mark and tell what it leaves bound?** In a dynamic world
   `Speaker` waits for `Dep`. `Dep` is bound late, and an after bind hook raises, or the bind is made inside an
   `except` block. `Dep` stays bound, but `Speaker` still raises `UnresolvedInputError`, also after
   `validate_resolution()` (run). The ruling of 2026-12-20 that this is no defect (#209) counted on
   `validate_resolution()` to tell the waiting classes, and since #531 it checks marked classes (and, at its first
   run after conjure, those that others are built on). Lending is decided: D92 and D100 lend what a lender binds
   after conjure, so a borrower of all that doesn't get `Dep` is a bug (S8). *Proposed:* yes. Nothing is undone, so
   what was bound is marked and told as in a window that commits; only its check is left out.
7. **Spellbook: should a conjure that fails change nothing?** In a new world a program binds two providers for one
   parameter, and `conjure()` raises. The Book's settings are final and the world is automatic now: the Book can't
   drop the extra provider, and `conjure(dynamic=True)` there runs automatic (run). *Proposed:* seal the settings and
   settle the kind of world only when a conjure succeeds.
8. **Spellbook: who ends a Book that never conjured, when its world ends?** A program binds `Needs` into a second
   Book of the world "jobs", and never conjures that Book. The world ends: the conjured Book ends with its root, the
   other one lives on, and `Needs` can't be bound in a new world of that name (run, with ids counted for the
   process). *Proposed:* the end of a world ends its Books that never conjured, too (D57).
9. **Configuration: should a second Book be refused another Book's settings object, or borrow it?**
   `Spellbook(aetheric_frame="two", configuration=cfg)` twice, then `one.cleanup()`: the other's next bind raises
   "SpellbookConfiguration has already been cleaned" (run; S2). `create_new_preset_spellbook()` hands one object to
   two Books the same way. D64 already gives each thing one owner. *Proposed:* refuse the second Book when it's made,
   with an error that says why; the design doesn't promise the preset call.
10. **Spellbook: may a bind hook hold up other threads' binds?** A hook that runs before a bind starts a thread that
   binds on the same Book, and waits for it: after 30 seconds that bind is refused (run). *Proposed:* keep one bind
   of a Book at a time, hooks included, and say that a hook must not wait for another thread's bind on its Book.

### Open questions: SpellCompiler

1. The lifetime rule looks one step. `Report` (`unique`) takes `Builder` (`many`), which takes `Session`
   (`unique_per_spell_space`): conjure accepts it, and `Report` keeps the `Session` after its space closed it. A
   `SpellContract` does the same (B24). The Binding Pipeline's signed line says that a `unique` which takes something
   with a shorter life is refused. *Proposed:* the rule looks through a `many`, and at what a contract gets.
2. Should a fault of the plan step (it makes the build plan) be a fault like any check's? `SpellMap(Db, override="x")`
   bound late: the bind returns, the first meld raises `PhaseExecutionError`, and later melds an internal
   `RuntimeError`, with no incident. *Proposed:* yes: the report at conjure, and after it a broken class with its
   reason and incident (D13, D14, D25).
3. After conjure, somebody binds a `unique` that takes a `unique_per_conduit`. The bind returns, and the first meld
   raises. Conjure refuses the same wiring. Does "the check follows in the same call" (D13) mean the graph rules too?
   *Proposed:* no. The bind checks the class on its own, and the design says so; the transactions guide says only that
   the structural check runs.
4. Should the design promise that `validate_resolution()` answers as a world built fresh would? A bind that lands
   while a meld checks a consumer can be missed, and `validate_resolution()` passes while that class stays refused.
   *Proposed:* yes, once that and the plan-step fault are repaired. The check keeps looking at marked classes only.
5. May an automatic world refuse what D9 and D83 say waits? It refuses an empty required `list[...]` and every
   `SpellContract` at conjure, although a meld's `override` could supply the value (D83). In every world, an
   `Optional[list[...]]` with nothing fails its meld with `TypeError` (B37). *Proposed:* keep both refusals and say so
   in the design; the optional list is empty.
6. Should `SpellMap(X)` follow a notch, as `x: X` does? After `Service` is notched to a new class, `x: Service` gets
   it, and `SpellMap(Service)` says nothing is bound (B7). On 2026-10-25 (#211) the owner ruled that a meld answers
   what was registered, and that a caller who wants a notch followed injects by the Protocol or the address; D53 came
   later. *Proposed:* yes, because a notch goes on working (D53).
7. The shipped skill page on injection promises that a `list[...]` gets its providers in bind order. A notch puts the
   new version last, and a later start that takes the saved plans keeps the first start's order (B40). Should the code
   keep that promise? *Proposed:* yes: the order of the binds, with a new version in the place of the one it replaces.
8. A parameter that Melder won't fill ends in Python's `TypeError` at the meld, bare or inside `MeldExecutionError`:
   `Sequence[Handler]`, one named `cls` (S24), or a `__new__` that asks something else than `__init__`. Should Melder
   say it? *Proposed:* fill `cls` and `self` like any other; for the rest the meld raises Melder's error, naming class
   and parameter. `__new__` still counts.

### Open questions: Change control

1. **Should a bind made while the program handles an exception count as failed?** Case: `except ImportError:
   book.bind(Fallback)` is recorded as aborted, never checked or lent, and a class that collects that name doesn't get
   it. A conjure made there works, and is recorded as aborted. *Proposed:* no. Only an exception that leaves the window
   fails it.
2. **A meld that a bind on another thread overtakes: "broken", or "try again"?** Case: one thread melds a class that
   takes a list of plugins while another late-binds a plugin. About 4 in 100 such melds raise "failed its full check"
   and leave a broken incident, and the next meld works. *Proposed:* refused as "try again", with no incident, as D19
   refuses a meld that meets a bind.
3. **Which melds does a change pause?** Case: `root.disable_meld()` and then `root.notch_spell(...)`: the paused melds
   run. And a child conduit opened while a notch waits melds beside the switch. *Proposed:* all conduits that it
   touches, new children too, and afterwards the change puts back what it found.
4. **What may a call inside an open window do?** Cases: inside `book.transaction("bind")`, `root.link(other)` waits
   30 seconds for the thread's own window and raises, and `cluster.add_and_share_spell(...)` leaves that window open
   after its block. Inside a link window of A and B, `A.link(C)` claims nothing on C. *Proposed:* only a call of the
   same kind joins, it claims what it touches or is refused at once, and no call waits for its own thread.
5. **May D37 say which creations wait?** D37 says that creating a world waits for a load. The load claim that the
   owner approved for #209 holds only the named world, so "billing" is made at once beside a load into "shop".
   *Proposed:* D37 says "creating a world that the load holds".
6. **May D34 say which incidents keep the flag up?** D34 says that the flag is off only with no open incident. #475
   keeps an incident that owes a repair open past a passing check, which drops the flag, and one that points to a
   cause can stay so too. *Proposed:* the flag follows what owes a check, and D34 says so.
7. **When work left for after a change fails, should the error say that the change stands?** Case: a conduit borrows a
   class, the borrow commits, checking the class can't get its turn within the limit, and the borrow raises a timeout
   that says nothing about the loan. *Proposed:* keep raising, and name what stands, as D78 does for research.
8. **Who are the information checks for?** Five are built. Nothing in Melder runs them, but a program that finds a
   world can run them, replace them and add its own. *Proposed:* they stay internal until the change management epic
   (#371) is taken up, and the design promises only that a built-in one changes nothing.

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
5. **What must the switch that refuses every change after conjure stop?** With it on, a bind, a link and a transfer are
   refused, and `notch_spell`, a block and a child's `upgrade_to_normal` still go through (bug B4; the switch's own
   text says that it refuses every new change). *Proposed:* every change of structure or of sharing is refused, and
   the error names the switch. A check (`validate_resolution()`) stays.
6. **Does the linking switch cover clusters?** With linking off, a sharing cluster links `a` and `b`, and
   `a.sever_link(b)` is refused (bug B13). *Proposed:* the switch stops a cluster's links too, and severing is always
   allowed, as the setting's own text says.
7. **What does `disable_meld()` hold?** On a root: its own melds and every spell space below it, not its children's
   melds. On a child: its own melds, not its spaces'. In an automatic world: nothing. A notch or a leader's
   unelection lifts it (bug B33). *Proposed:* the conduit and every scope below it, and an error in an automatic world.

### Open questions: ConduitWard

1. Canvas 1: what does `read` stop? *Proposed:* the borrower gets an object that is there, and is refused before a
   new one would be built. A warm meld may not get slower for it (D18), so it's settled where a spell is checked.
2. Canvas 7: somebody takes back a spell by hand that a cluster or another spell still needs. *Proposed:* it goes,
   as today, and the call says who else had asked for it.

### Open questions: Ownership Transfer

1. Canvas 16: what borrowers get after a transfer is decided (D86, D87). Still open: under the default, should the
   call name the borrowers by hand that have lost the spell? *Proposed:* yes.

### Open questions: ConduitCluster Auto-Sharing

1. **Does a member's leave empty a sharing cluster's store?** A cluster that shares everything has a leader. `a`'s
   `Bus`, unique per cluster, takes `b`'s `Config`. `b` leaves: the store drops the `Bus`, nothing ever closes it, and
   `a`'s next meld of `Bus` raises (bug K1). The signed line says that nothing is let go from that store, and the
   later plan of #604 left a sharing cluster's store as it was. *Proposed:* the line holds, and the store closes the
   `Bus` at the cluster's end.
2. **May a conduit that isn't a member lead a cluster, or share into it?** Today `elect_leader` takes any root of the
   world, and `add_and_share_spell` takes a spell of a conduit outside the cluster (bug K6). Such a leader stays
   recorded after it has ended. *Proposed:* both are refused.
3. **Should a cluster say what it couldn't share, and share it when it can?** Two unlinked members join a default
   cluster and both calls return; with a leader elected, `b`'s meld of `a`'s cluster spell raises `KeyError`. In a
   sharing cluster, a pair whose policies refused the link stays unshared after they open and link (bugs K3, K4).
   *Proposed:* every join raises and names what it couldn't share, and a refresh shares over a later link, in both
   kinds.
4. **Which calls of the cluster object are public?** A program writes the `members` of `get_cluster("team")` or calls
   `add_member`; nothing checks, and a cluster with a leader can then not be deleted. *Proposed:* `elect_leader`,
   `unelect_leader`, `add_and_share_spell`, `remove_and_strip_spell`, `get_members`, `describe` and `cleanup`. The rest
   is Melder's own.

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
6. **What does the end of a root owe a meld that is still building?** A worker builds a `unique_per_conduit` `Session`
   with `close` while the main thread calls `root.cleanup()`. In an automatic world nothing waits: the worker's meld
   fails, and a `Session` that takes nothing is never closed (bug M13). *Proposed:* no wait is added there (an
   automatic world has no gate, D4), but what the meld still builds is closed, and the meld raises Melder's own error.
   A dynamic world keeps its second (D21), with the same closing after it.
7. **Should a failing meld give back a lease that nobody will ever hold?** A pool with a limit of 1. A `many`
   `UnitOfWork` takes the managed `Session`; then another part of the same meld raises. The `UnitOfWork` is dropped,
   and the pool stays used up until the root ends (bug M3). *Proposed:* yes, when no scope keeps the object that took
   the lease. One that is kept gives it back by its own disposal.
8. **Should a meld refuse an `override` that it would ignore?** `Service(repo: Repo)`, where `Repo` (`unique`) holds a
   `many` `Conn` and exists: `override={"repo>conn>url": "test"}` leaves the old url, without a word. And
   `override={"__args__": [a], "repo": b}` takes `a` and drops `b` (bugs M6, M7). *Proposed:* refuse both, as D9
   refuses what is unclear. For an idle pooled object, build a new one instead, as the pool guide says.
9. **Should a failing constructor look the same for every class?** `Clock` takes nothing, and its `ValueError` comes
   out as it is. Give it a dependency, and the same raise arrives as `MeldExecutionError` (bug M11). *Proposed:*
   `MeldExecutionError`, chained from the cause, for every class, said in the release note (D60). The price: a program
   that catches the class's own error stops catching it.
10. **May a notch hold melds of spells that it doesn't move?** A child conduit that melds an unrelated `Clock` waits
   while `Store` is notched. D17 says that fixing one spell never stops the others. *Proposed:* it stays, and the design
   names the notch as the exception, because it moves a whole lineage of conduits at once.

### Open questions: Creations

1. Canvas 3: a dependency comes in after the first object that uses it, by a purge, an `override`, a notch, a new
   plugin, or a transfer. Then the first object is closed after it. Is the order kept there, too? *Proposed:* yes,
   by a list of places for each store, which the end walks backward. Agents work exactly like that, and no error
   tells them. melder_0 measured both ways on 2026-12-25 (#457), and both put the four cases right that were tried.
   The transfer wasn't tried. A list of places costs a warm meld of a `many` with a disposal method 14 to 18 ns,
   about 3%. A number on each object costs 66 to 74 ns, about 13%, and about 690 ns more at the end of every short
   scope. An object without a disposal method pays for neither. Not tried yet: several threads in one store, the
   purge of one object, and a transfer. The ticket is #470.
2. Canvas 2 (#469): what happens when a `unique` function returns `None`? *Proposed:* the meld raises, names the
   function, and says that there is nothing to keep.
3. Canvas 4: may an object that is finished late land in the next use of a scope? *Proposed:* no change here, and
   the guide says that a scope is only ended when nothing works in it any more. What a child conduit does when
   somebody still uses it after its return is a question for Conduit (#436).
4. D54 (#460): an object that exists already is purged, and its disposal methods run. Nobody can build it again, so
   what does the next meld give? *Proposed:* it raises, and says to bind a new one. Today, it gives the same object.

### Open questions: Crystallizer

1. **Should a failed automatic checkpoint be seen when logging is off?** (#488) Today it's only logged, and Melder's
   logging is off by default, so a program that didn't switch it on hears nothing. *Proposed:* report it in a way
   that a program can ask for.
2. **Should a program of one file load the rest when a class was deleted or renamed?** (#524) The owner chose it
   on 2026-12-29 and took it back the same day, to keep it simple and look again later.
3. **When may a checkpoint be taken?** By D1, structure recorded wrong is a defect, and by D56 no index has only
   parked versions. Case, with automatic flush on: the first change an hour after the last automatic checkpoint is a
   notch of `Pricing`. The checkpoint holds both versions parked, and the next start says "complete" and has no
   `Pricing`. *Proposed:* take the automatic one when the change has ended, none during a load or the program's end,
   and let a manual one wait.
4. **How should a saved world with a broken spell load?** Case: a late bind closes a cycle, and the world goes on
   (D13). A load of its checkpoint is refused at conjure (D5), so the healthy classes don't come back either, against
   D30. *Proposed:* a load keeps such a spell bound and broken and names it, as the running world did. D5 stays for a
   program's own conjure.
5. **Which text does a version keep?** Case: version 1 of `Pricing` is bound; its file is edited, version 2 is
   notched in, and version 1 is blocked. Version 1's saved text is now version 2's, so bringing back version 1 gives
   version 2. *Proposed:* a version keeps the text of its first note, which can still differ from the code that runs
   when the file was edited before that note.
6. **Should recording that starts late be refused?** Case: bind `OrderBook`, switch recording on, save, and load in
   a new run: the load says "complete", and there is no `OrderBook`. D38's reason is that a recorded world must not
   start out wrong. *Proposed:* a clear error when recording is switched on while a dynamic Book has bound classes.
7. **One changed text refuses a whole load: change the code, or the signed line?** Case: someone adds a comment to a
   kept copy in a saved file, and the load refuses everything, while the signed line says that what doesn't match is
   left out and reported. *Proposed:* keep the refusal, so that nothing is half built, and change the line.
8. **Should a saved conduit carry its frame's settings and its cluster?** Case: a conduit with rooms on, in cluster
   `team`, loaded into a new program has neither. The report says that the frame's settings are missing, and nothing
   about the cluster. *Proposed:* carry both, and until then name the cluster too.
9. **Should a module without a file run at load only when something imports it, as a kept copy does?** Case: an
   agent's module imports `report_mail` inside a method. A load runs `report_mail` at once, while a kept copy of the
   program's own file would wait (#539). *Proposed:* the same rule for both.
10. **Should a shared store keep formations for each profile?** Case: two programs with two profiles share one SQLite
   file and both save "web"; the first one's formation is gone. *Proposed:* yes: keep them by kind, profile and name.

### Open questions: MutationResearch

1. **What does comparing two versions compare, and when may it say "identical"?** Two classes of one file compare as
   identical, and two versions in two files as one module added and one removed. Without saved text, "structural" and
   "parts" answer identical for changed code; with it, a changed constant is identical by structure.
   *Proposed:* compare the bound class or function itself, never say identical where text was missing, and let
   "structural" compare assignments and every definition of a name.
2. **Can a version be filed in a line of work?** With research on, each new version is filed in the lane "default", and
   a filed version can't be filed again unless the set is wound back to before it. An agent makes the lane
   "try-cache", binds its new class and files it there: refused. A design note of July 2026 calls a lane one object's
   line of versions. *Proposed:* this isn't meant; the agent names the lane for what it binds next, as it names a
   campaign.
3. **Which compositions are current, and what is their history?** "pricing" (version 1) and "billing" (version 2) are
   registered without a lane, both in "default": asked which compositions hold version 1, research names none. A
   composition in "default" also returns nearly every event as its history. *Proposed:* a composition is current until
   a newer one names it as its parent, whatever its lane; its history is the events that name it or its members.
4. **Whose are the campaign label and the staged parents?** Agent A stages two parents. Agent B binds something in
   another world first, and B's version gets A's parents. *Proposed:* both belong to the thread that set them. D2
   (Melder doesn't manage agents) speaks for leaving it; D1 (a structure recorded wrong is a defect) speaks against.
5. **Should a notch make the new version a child of the old one?** Version 2 is staged beside version 1 and notched
   to. Research records the notch as an event, but no parent, and the comparison of compositions pairs versions only
   by parents: it shows one member removed and one added, not one that moved. *Proposed:* a staged version takes the
   active one as its parent, unless somebody staged parents. The other way is to let that comparison read the
   notches.
6. **Code that wasn't saved.** Saving the text of your own files is off by default. Bind a class, then edit its file:
   research shows today's text (marked), and a synthesis uses it without saying so. *Proposed:* a synthesis takes
   saved text only, and refuses without it.
7. **A campaign after a load.** An agent labels "add-tax", binds 300 versions, saves, restarts and loads. The campaign
   view lists only what is in the newest 200 events, though every version keeps the label. *Proposed:* the view reads
   the versions' labels too.
8. **A retired version.** `cleanup_spell` leaves it in the history, but its code is gone, so it can't be shown or
   compared. *Proposed:* it stays like that, and the design says so.

### Open questions: Nexus: settings and access rules

1. **Does "a rule laid over a profile only narrows it" cover the program's own builtin allows?** The signed line
   settles imports: a layer only narrows the profile under it, and the roots that the program names are the whole list.
   Under `hybrid`, `allow_builtin_names("open")` still gives room code `open` back. *Proposed:* the line is about the
   `precision` layer; the program may widen builtins, and the line says so. F22, F25 and F27 bear on this.
2. **Does what a room handed out work after the room ends?** An agent takes the root conduit from a capability room,
   the room is closed, and the conduit still melds. A signed line (#419) says that nothing that a room handed out works
   after it ends. *Proposed:* what is out stays usable, the room only releases its own references, and the line says so.
3. **What does a rule do that doesn't fit the world?** With a room on `shop` open, the program hides `Basket` before
   it is bound: the commit raises, the rule is in force all the same, the room keeps its old rules, and no new room
   links `shop`. The same for a rule about a spellframe that holds two spells, or about a spell that has ended.
   *Proposed:* the commit is accepted. A rule that matches nothing waits for its spell, and one that matches several
   closes or opens all of them, but an allow keeps to the spell that it matched when it was set (#594).
4. **What ends when one of a room's worlds ends?** A room is linked to `shop` and `billing`, and `shop` ends. The
   signed cleanup line says that a room ends when its world ends (#419); what the room's users then see is open on
   #312. Today the room stays, `shop` keeps its place in the limit, and until a world named `shop` exists again the
   room can't link another world or refresh all its worlds.
   *Proposed:* the room loses `shop`, frees its place, says that it ended when asked, and goes on.
5. **Do switching Nexus off and new settings reach open rooms?** After `deactivate()` an open room goes on with all
   its commands, a change of rules made meanwhile reaches it only with the next refresh or change once Nexus is on
   again (F46), and a world that new settings deny stays linked. *Proposed:* settings bind what is done from then on. A
   change of rules reaches the open rooms also while Nexus is off, and removal works while off, as `rift.cleanup()`
   does.
6. **Which settings belong in a record?** With the Crystallizer recording, a program builds settings, freezes them to
   compare and never installs them. A load of that record switches Nexus on with them. *Proposed:* only settings that
   Nexus holds reach the record, and "on" only when Nexus was switched on.
7. **Is a call that raises meant to change nothing?** A link whose rules can't be built leaves the new world linked
   and counted, and every read of it raises. A whole set of rules whose command rules are refused has already put its
   view rules in force. *Proposed:* yes. Check everything first, and then put it in place.
8. **Does D79 cover the worlds of the `indexed` mode?** A room makes `ops` and is removed: `ops` stays, and keeps its
   place in the count. *Proposed:* such worlds are shared by name and stay until they're removed. A new decision says
   so, and D79 holds for the other two modes.

### Open questions: Nexus: rooms

1. **Is a world that Nexus made one of the room's worlds?** A room calls `get_nexus_frame()` for a world that Nexus
   made, the shared one of the default mode or one that another room made, and gets its root without linking it (F29).
   A signed line says that a room reaches only the worlds that it's linked to, through every call (#428, #615).
   *Proposed:* keep the call, and name it as the one exception, set by the Nexus frame mode.
2. **Should a waiting check hold up the room's other commands?** Agent A's script waits ten minutes. Agent B in the
   same room asks for a check. From then on nobody in the room can even list conduits until A's script ends, and if
   A's script then runs a command, both stop for good (#323, #344, #593). *Proposed:* no, only the check waits, as
   #274 meant for a running script. One script at a time stays as today, and whether a run can be stopped stays with
   #345.
3. **Should a command still raise when its work is done?** In a static room, `execute_target_method("add", "tea",
   bind_as_name="x")` adds the tea and then raises `TypeError`, because the text that comes back can't be held weakly.
   An agent that tries again adds it twice. A listener that raises does the same, except as a check or a run starts.
   *Proposed:* as for research (D78), it still raises, and the error says that the work was done.
4. **Should code run that names a world the room isn't linked to?** `execute_codegen("result = 1",
   frame_name="nowhere")` is accepted today, under the `safe` rules (#311). *Proposed:* refuse it, and name the
   linked worlds.
5. **Who ends a module that a room has published?** An agent publishes `report_tools`, and the room is closed: the
   module stays loaded, and its name stays taken, until the process ends (#344, items 2 and 11). *Proposed:* it
   stays, like an object that is out in the program, and the design says that it's the program's from then on. A call
   that takes it back waits until somebody needs one.
6. **Has a returned scope left the room?** A program opens a scope without a name in a linked world and returns it:
   the room's views still list it as a live lesser conduit, and `has_conduit_id` answers True, while the commands that
   use it say that the id isn't found. *Proposed:* it has gone, and a listing leaves it out, once publishing each
   return is measured to be cheap enough.
7. **Should a held view helper end on a change, in every room?** In a capability or codegen room a held helper raises
   after a change of rules, a refresh or a link, and the caller takes a new one. A static room's goes on, showing what
   was live, under the old rules (F38), against the signed lines on the live room (#428) and on rule changes (#423).
   *Proposed:* yes. A held helper shows what comes later in every room, and a change of rules, a refresh or a link ends
   it.
8. **Should `safe` refuse `super().__init__()`?** An agent writes an error class that calls its parent, and the check
   refuses it. Every profile also refuses `global` and `nonlocal`. *Proposed:* keep what guards against reflection,
   and say it in the profile docs. Letting `super().__init__()` through, and `nonlocal` under `full_access`, would
   each be a change with its own ticket.
