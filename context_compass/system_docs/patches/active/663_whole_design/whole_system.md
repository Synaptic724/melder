# Whole system: draft for the whole design (#663)

**Signed off:** Not yet. Lines marked with a decision or a ticket are signed already.

## For src_architecture_design.md

### Main parts

The names are those of the context docs. A group is one of `hld.md`, section 3, or "Supporting".

**Registering, checking and building**
- **Binding Pipeline (Bind, Spell, SpellIndex):** identity, address and versions of a spell (*recovered*, read)
- **DI Descriptors and Contract Sockets:** `SpellMap` and `SpellContract`, what a parameter asks for (*recovered*, read)
- **Spellbook Core (Binding and Conjure):** one Book's spells, its bind windows, its one root (*recovered*, read)
- **Spellbook Configuration and System State:** a Book's settings and hooks, set before its root (*recovered*, read)
- **SpellCompiler and Validation Pipeline:** what a spell needs, its check, its build plan (*recovered*, read)
- **Meld Resolution Runtime:** the only way from a spell to an object: may it run, build or find (*recovered*, read)
- **Creations and SpellSpace:** the live objects of each lifetime, their order, spell spaces (*recovered*, read)
- **Managed Spell Pools (ManagedSpellQuantity, ReleaseManagedSpell, ManagedSpellLease):**
  the pools of managed objects, and giving an object back (*recovered*, read)
- **Conduit Runtime (Normal and Lesser):** scopes, their pools and hooks, and the public door (*recovered*, read)
- **ConduitWard and Contracts:** who may borrow which spell: links, loans, blocks, transfers (*recovered*, read)
- **ConduitCluster Auto-Sharing:** clusters, what members share, the leader's store (*recovered*, read)

**The worlds**
- **Aether Singleton (Global Runtime):** the one root of the process: worlds, spell ids, services (*recovered*, read)
- **AethericFrame Services:** one world: its mode, roots, names, taken addresses, clusters (*recovered*, read)

**Order among changes, and what is known about them**
- **Transaction Admission Plane (Scope Acquisition):** a world's open changes and their claims (*recovered*, read)
- **DevOps Control Plane:** a world's verdicts, owed checks, incidents and change records (*recovered*, read)
- **DevOps Information Strategies:** read-only views over what DevOps has registered (*recovered*, read)
- **Aetheric Mediator Plane:** claims above the worlds, for making a world and for loading a record
  (*recovered*, read)

**The services on top**
- **Crystallizer Root, Persistence Record, And Module-World Surfaces:**
  the record of a world's structure, saved source and modules, and the rebuild (*recovered*, read)
- **MutationResearch:** the history of versions: lanes, compositions, differences, candidates (*recovered*, read)
- **AR Runtime Surface (Nexus, Rift, RiftSpace):** Rifts, rooms, and what is published of worlds (*recovered*, read)
- **Codegen Internal Engine:** checking and running the code of a codegen room (*recovered*, read)
- **Nexus Descriptor And ACL Managers:** published descriptions, and the access rules over them (*recovered*, read)
- **RiftSpace Workstation And Command Surface:** a room's bound objects and its commands (*recovered*, read)

**Supporting**
- **Public API and Runtime Guardrails:** the package root, its exports, the checks at import (*recovered*, read)
- **Packaged Hardcopy Documents And Public Helper Exports:**
  the documents and helpers that ship in the package (*recovered*, read)
- **Logging and Initialization Helpers:** the process's logging provider, and the making of ids (*recovered*, read)
- **Spell Examination Profiles:** what reflection says of a candidate or a bound spell (*recovered*, read)
- **PhaseScheduler and UnitOfWork Orchestration:** a conjure's phases over a pool of workers (*recovered*, read)
- **Enum Names and Recorded Terminal Intent:** enum names as input and as saved (*recovered*, read)
- **String Enum Value and Persistence Compatibility:** which enums are strings, and old values (*recovered*, read)
- **Storage Folders** says where everything that Melder stores lies. It uses nothing else of Melder, so code that
  runs at import can use it. Each part keeps its own saving, loading and cleanup. (signed, #488)

### Who may use what

Every part that saves or loads asks Storage Folders for its folder, for both. No part works out a folder itself.
(signed, #488)

**Who uses whom today** (*recovered*, read). "Uses" is an import, a call or a held reference, not what is allowed.
In the table, Compiler is SpellCompiler, Ward ConduitWard, Frame AethericFrame, and Research MutationResearch.

| Part | Uses |
| --- | --- |
| Binding | Compiler, Spellbook, Meld, Creations, DevOps |
| Spellbook | Binding, Compiler, Conduit, Ward, Meld, Aether, Frame, DevOps, Admission; reports to the three services |
| Compiler | Binding, Spellbook, Meld, Creations, Aether, DevOps, Nexus |
| Meld | Compiler, Creations, Spellbook, Binding, Aether, Frame, DevOps |
| Creations | Binding, Conduit |
| Conduit | Meld, Creations, Ward, Spellbook, Binding, Compiler, Frame, DevOps, Admission, Crystallizer, Nexus |
| Ward | Spellbook, Binding, Conduit, Creations, Compiler, Meld, Aether, Frame, DevOps, Crystallizer |
| Aether | Frame, Conduit, Ward, Creations, Compiler, DevOps, Admission, Mediator, the three services |
| Frame | Aether, Conduit, Ward, Spellbook, Binding, Creations, DevOps, Admission, Crystallizer |
| Admission | DevOps |
| DevOps | Compiler, Spellbook, Binding, Frame, Admission |
| Mediator | nothing of Melder but utilities |
| Crystallizer | Aether, Frame, Spellbook, Binding, Compiler, Conduit, Ward, Mediator, Research, Nexus |
| Research | Crystallizer, Aether, Frame, Binding, DevOps |
| Nexus | Aether, Frame, Spellbook, Binding, Compiler, Conduit, Ward, DevOps, Crystallizer, Research |

All but the Mediator are in one circle of uses (*recovered*, read). Which uses should go is open (#321).

**Forbidden by a signed decision**
- The Mediator doesn't depend on the Aether (D24). Kept.
- No part changes another part's data (D59). *Not kept:* the list below.
- The Crystallizer builds a world by the normal public calls, with no special loader; only configurations are loaded
  directly (D29). *Not kept in full:* a load also calls private methods of the Aether, Spellbook, ConduitWard and the
  clusters' registry (*recovered*, read; no ticket).
- MutationResearch answers from what the Crystallizer holds, and doesn't act (D41).
- Nexus makes a world through a Spellbook, and hands out a conduit, never the frame (D44).
- Only Melder changes a SpellIndex (D55). *Not kept:* anybody can call the index's own methods (#465).
- Melder takes none of the user's own modules into its care, and replaces none (D42).
- `cleanup_spell` doesn't go through admission (D23).
- Agents reach incidents through their room; the Conduit gets no public way to them (D27).

**Published, and no decision:** the borrower asks and names the owner; two worlds never link (*recovered*, read).

**Who writes another part's data** (against D59; *recovered*, read; no ticket). Nine of the ten places in `hld.md`
still hold:
1. ConduitWard: two Books' maps and a spell's owner, at a transfer.
2. Conduit: ConduitWard's data, when a scope is made or returned, and when an upgrade fails.
3. Spellbook: Meld's lookup fields, when it wires a conduit.
4. SpellCompiler: the finished plan, into Meld's creation context.
5. Conduit: Meld's lookup fields.
6. Spellbook: a Conduit's fields and ConduitWard's link policy.
7. Spellbook: marks on its spells, such as "active", which are the Binding Pipeline's.
8. Meld, SpellCompiler and a transfer in ConduitWard: marks on a spell.
9. Aether: a world's configuration.
- Gone: Nexus writing into a Spellbook (since 0.2.8352).
- Not in `hld.md`: ConduitWard, Spellbook and a load write what is blocked or whitelisted onto spells and indexes.

### What holds everywhere

*Where Melder stores things* and *Loading what was saved* stay as signed, but #506, named there, is repaired.
#### Kinds of world
- A world is automatic or dynamic. The first conjure settles which, and every later one inherits it (D3).
- In an automatic world, what a Book has bound, made active, shared and owns stays after conjure. It needs no later
  check and has no gates. Roots still come and go. Whether the promise is the Book's or the world's is open (D4).
- Conjure refuses a broken graph in both kinds (D5). Only a dynamic world is recorded (D28) or has incidents (D25).
- A person's program lives by the same rules as an agent. There is no second set (D32).
#### What a change leaves when it fails
- A late bind that fails its check stays bound and broken, and the call raises. In a window of binds or a scan, what
  was bound before stays (D13).
- A notch to a version that fails its check stands. The call raises and names the version to go back to (D14).
- Every broken spell has an incident. What is broken because of another points to that one's (D25).
- A change that research can't record is finished, and then raises (D78). For the other services, see question 1.
- A transfer that fails halfway takes back what it can; the error and an incident say what it couldn't (D16). One
  that meets a taken place, would leave a lent managed object behind, or can't keep a borrower changes nothing
  (D71, D74, D86).
- A load that fails takes back all that it built (D73). What else a failed call leaves stands with its part.
#### What one change holds up
- Changing, checking or repairing one spell never stops the others (D17).
- A spell's plan is replaced through that spell's creation gate: close, drain, replace, open. A meld's own rebuild and
  a notch wait up to 30 seconds. The meld path and its lock stay as they are (D18).
- A check of a whole Book waits at a gate for one second at most, and then raises (D18). *Not kept:* it waits longer
  for a meld inside the class (run at 0.2.8431: 5 seconds, then it finished). No open ticket.
- A meld that meets a spell in the middle of another thread's bind is refused at once (D19).
- The end of a root waits one second at most for the melds inside, and goes on with a warning (D21).
- Changes that touch different things run side by side. On the same thing, a request gets in, waits, or is refused
  with the name of who holds it (D23). The wait is 30 seconds unless set (*recovered*, read).
#### Identity
- An identity is one actor on one thread. Above the worlds a claim belongs to an identity. A call inside its own open
  session joins it; another identity gets in only when it names the session (D22).
- One record profile is active for the whole process (D40). Whether that fits D22 is open (question 3).
- Melder doesn't manage agents. When their changes collide they settle it, and Melder says what is broken (D2).
#### Cleanup and ownership
- What a part holds ends with its scope: once, in a fixed order, children before their parent, and nothing is left to
  the garbage collector (D57).
- Whatever holds a reference releases it, also a borrowed one, which it doesn't end. Each thing to be ended has one
  owner. Each design says who owns what, when and how it is released, and what a later call does (D64).
- Cleaning up a spell disposes nothing that it built. An object belongs to the scope that built it (D11).
- A call on something ended raises; `meld` on a child conduit that is back in its pool isn't checked
  (*recovered*, read).
- The end of a scope runs all its steps, and then raises the failures together (*recovered*, read).
- `with` ends a conduit or a spell space. On a Book, the Aether or a world it only holds a lock (*recovered*, read).
#### Threads
- The whole runtime is safe to use from many threads (D62). *Not kept:* #410, #516, #593.
- Each value that changes has one part that owns it. Each part says whether it is for one thread only, one object on
  each thread, or one object for all of them (D63).
- Work that runs side by side has a parent that waits for it (D61). Two places don't wait to the end: the end of a
  root (D21), and a conjure phase that times out (*recovered*, read).
#### Spell ids and addresses
- A spell's id is the code of what is bound; for an object that exists, its class's code and its data. An installed
  package counts with its version. How it is bound isn't part. The same object registers once (D6). Two different
  objects that look alike count as one today; whether they should is open (#462).
- A package that can't be read stops no bind: a warning names it, and its classes count with an unknown version (D82).
- One registry owns the ids, for the process or for each world, as set; the first world settles which (D7).
- An address is the spellframe, or else the class name, plus the binding name, without the module. One address has one
  active spell in a world (D84).
#### Borrowing and versions
- Who borrows an index follows the lender's active version; who borrows a spell id keeps that version. At a notch the
  borrowers move in the same step, and each checks at its own meld (D33).
- Every version of an index is bound as its first was (D10), and an index has an active one (D56). *Not kept:*
  `remove_from_spell_index` leaves the version parked in an index of its own (D56).
- A lookup by spell id answers with that version, never another (D88).
- A lender blocks a version or a whole index (D91). `block_all` lends only what is whitelisted, `whitelist_all` all
  but what is blocked, and the narrower setting wins (D94).
- A borrower holds every part that it builds with (D99). What it built and keeps stays usable after a loan ends (D98).
- A transfer that keeps the shares moves them to the new owner, or is refused (D86). A cluster follows (D87).
#### The package and the process
- Melder needs Python 3.14 or newer and no other package (D49). *Not kept:* it still requires pip.
- The core and the services are one package with one release (D58). The services are set up in one order: Aether,
  Crystallizer, MutationResearch, Nexus, then the worlds (D39). The order of restoring and ending is open (#321).
- Nothing public is promised to stay until the interface is stable, after 0.4 (D60).
- Melder is no protection against hostile code, and its rooms are no sandbox (*recovered*, read; published).
#### Errors, logging, incidents
- A call that Melder refuses or can't finish raises to its caller (*recovered*, read).
- An error says what failed, why, and how to fix it; new and changed code is held to that (*recovered*, read).
- Logging is off until a program switches it on, so what is only logged goes unseen (*recovered*, read).
- In a dynamic world Melder opens and closes incidents itself, and keeps each world's last 256 changes and last 256
  closed incidents in memory. Agents reach them through a room (D25 to D27). *Not built in full* (D26).

### Methods and structure

As `hld.md`, section 4, "Architecture and methods" (D59, D61, D63). No exceptions.

- `contracts/a_package_for_others`: others install, call and extend Melder (D59).
- `principles/information_hiding`: each part hides how it works, and promises what others may use (D59).
- `deployment/modular_monolith`: one release; each fact belongs to one part, which alone changes it (D59).
- `domain/responsibility_driven`: each decision has one owner that has the facts (D61).
- `concurrency/structured_concurrency`: work side by side has a parent that waits for it (D61).
- `concurrency`, the free-threading page: each part says how many threads may use it, and how (D63).

### Open questions: the whole

They stand on #398 in full, under "Next questions".

1. **When the Crystallizer or Nexus can't hear of a change, does the call raise all the same?** For research it
   does, at its end (D78). *Proposed:* the same for them. The error says what is bound, and which service
   doesn't have it.
2. **How far does "nothing changes in an automatic world" reach?** Case: a second Book conjures a root in a live
   automatic world, and today it can (D4). *Proposed:* to each Spellbook. The world can still gain and lose roots.
3. **Which service may call which, and what may one agent change for all the others in a process?** Case: one agent
   switches the active record profile, and another agent's changes are recorded there from then on (D40; #315, #317,
   #319, #321). *Proposed:* a talk of its own.
4. **What may an agent see and do in a room, and what holds it back?** (#338, #344, #345) What a room is for, and
   what each kind may change, are decided (D51, D52). *Proposed:* a talk of its own.
5. **May a meld that is about to build a `unique` look up its owner once more under the lock?** Case: a conduit melds
   a spell while it is being transferred there, and a second object appears that nobody closes (#410, D18; run on
   0.2.8346). *Proposed:* yes, once its cost is measured. An index move needs no pause.

**Dropped from the old list** (for the architect, not design text):
- "From when can people count on what is public?" D60: once stable, after 0.4. "Is a half-built world left?" D73: no.
- "What does a change mark, and how far does a check reach?" Built (#385, #386, #387, #392); the design draft on #531
  still waits for a yes. Only #410 is left of it: question 5.

## Evidence

- Uses table: melder_design_eng's tables on #398 (at 9758736c4 and 95febb9be). Imports between parts compared from
  95febb9be to d9e5b1b03: new are Aether to SpellCompiler (`aether.py:24-25`) and the load's and the cloud's imports
  of ConduitWard's enums. Held references weren't all traced again.
- Writers, under `src/melder/aether`. 1 `transfer_of_ownership.py:1553, 2122, 2348, 2420`. 2 `conduit.py:738,
  2903-2908, 3143, 3190`. 3 and 6 `spellbook.py:10954-10975`. 4 the three hydrators, such as `solo_hydrator.py:162`.
  5 `conduit.py:415, 422, 2660-2669`. 7 `spellbook.py:1828, 1891, 8400, 8405`. 8 `meld.py:1219-1269`,
  `compiler_phase_5.py:217`, `transfer_of_ownership.py:1612-1624`. 9 `aether.py:1923-1927`. Nexus's write into a
  Book was in `nexus_frame_manager.py`; gone with 444b88986. Blocked and whitelisted: `conduit_ward.py:3512`,
  `spellbook.py:8472, 8886`, `restore_engine.py:2519, 2542`, `graft_runner.py:520, 545`.
- The load's private calls: `restore_engine.py:2287, 2520, 3263, 3398, 3626, 3792`. Worlds never link:
  `conduit_ward.py:978`. Parked version: `spellbook.py:5963`. Built: #385, #386, #392 in 0.2.8395, #387 in 0.2.8407.
- The check's wait, run: dynamic world; a class held in its constructor; its missing input then bound, which marks it;
  `validate_resolution()` returned after 5.02 s, when the meld was let go at 5.0 s. By reading, the drain takes the
  gate's 30 s (`creation_context_rebuild.py:116`, `creation_gate.py:740`).
- Root end `conduit.py:225`. Wait limit `aetheric_frame_configuration.py:128`. Logging off
  `aether_utility_system.py:126`. pip `pyproject.toml:71-73`. #506 `asset_cache.py:193`.
- Ended scopes, `with`, failures together: `src_architecture.md:4099-4125`. Phase time-out: `hld.md`, section 4.
- Main parts: each component's purpose in `src_components.md`, and the #398 table.
