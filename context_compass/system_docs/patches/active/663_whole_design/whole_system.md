# Whole system: draft for the whole design (#663)

**Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
already; lines marked *recovered* are not.
Ids such as B2 or K13 are rows of `bug_report.md`, beside this file.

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

### Who may use what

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

### What holds everywhere

*Where Melder stores things* and *Loading what was saved* stay as signed; #506, named there, is repaired. *Not kept:*
the first: A14, A23, F10 and D70 (P24, P28); the second, besides #520: P27, P34.

#### What Melder is
- What has to be right is the structure that Melder records, not the objects that come out of it. A defect is
  structure recorded wrong or left stuck. The user's own objects aren't policed (D1).
- Melder doesn't manage agents. When their changes collide they settle it, and Melder says what is broken (D2).
- A person's program lives by the same rules as an agent. There is no second set (D32).

#### Kinds of world
- A world is automatic or dynamic. The first conjure settles which, and every later one inherits it (D3). *Not kept:*
  A6. A conjure that fails settles it too (*recovered*, run; S9).
- In an automatic world, what a Book has bound, made active, shared and owns stays after conjure. It needs no later
  check and has no gates. Roots still come and go. Whether the promise is the Book's or the world's is open (D4).
- Conjure refuses a broken graph in both kinds, and raises its report (D5). *Not kept:* B6, B36.
- Only a dynamic world is recorded (D28) or has incidents (D25).

#### What a change leaves when it fails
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

#### What one change holds up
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

#### Identity
- An identity is one actor on one thread. Above the worlds a claim belongs to an identity. A call inside its own open
  session joins it; another identity gets in only when it names the session (D22).
- Worlds made outside a load are claimed under the Aether's one identity, whatever the thread; the owner kept it so
  (signed, #209). Inside a world a claim belongs to the change that took it (*recovered*, read).
- One record profile is active for the whole process (D40).

#### Spell ids and addresses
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

#### Borrowing and versions
- Who borrows an index follows the lender's active version; who borrows a spell id keeps that version. At a notch the
  borrowers move in the same step, and each checks at its own meld (D33). *Not kept:* after a load (K19).
- Every version of an index is bound as its first was (D10), and an index has an active one (D56). *Not kept:* K10
  (`remove_from_spell_index`), P24.
- A borrower holds every part that it builds with (D99). What it built and keeps stays usable after a loan ends (D98).
  *Not kept:* K11, K12, K17.
- When sharing leaves a request that names no binding with two providers, its next meld raises (D96).
- A transfer that keeps the shares moves them to the new owner, or is refused (D86). A cluster lends from the new
  owner when it's a member, and else no longer (D87). *Not kept:* K14.

#### Cleanup and ownership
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

#### Threads
- The whole runtime is safe to use from many threads (D62). *Not kept:* #410, #516, #593, and many rows of the bug
  report, such as A22, B1, B2, F1 and F2.
- Each value that changes has one part that owns it. Each part says whether it is for one thread only, one object on
  each thread, or one object for all of them (D63).
- Work that runs side by side has a parent that waits for it (D61). Two places don't wait to the end: the end of a
  root, which gives its melds one second (D21), and a step of a conjure or a load past its time limit, whose piece
  may still run (*recovered*, read).
- Melder starts threads of its own only for a conjure and for a load (*recovered*, read).
- Code in a codegen room may start threads, and nobody waits for them (*recovered*, run).

#### The package and the process
- Melder needs Python 3.14 or newer and no other package (D49). *Not kept:* it still requires pip (#407, A10).
- The core and the services are one package with one release (D58). The services are set up in one order: Aether,
  Crystallizer, MutationResearch, Nexus, then the worlds (D39). The order of restoring and ending is open (#321).
- Nothing public is promised to stay until the interface is stable, after 0.4 (D60).
- Async comes later, as a kind of conduit; until then nothing in the design may stand in its way (D46).
- Code that a room made keeps that room's limits when a saved world is loaded (D103). *Not built:* F5.
- A room is no sandbox, and Melder is no protection against hostile code (*recovered*, read; published).

#### Errors, logging and incidents
- An error says what failed, why, and how to fix it; new and changed code is held to that (*recovered*, read).
- Logging is off until a program switches it on, so what is only logged goes unseen (*recovered*, read). A program's
  logger that raises can leave a call half done (*recovered*, run; A11, A12).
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

**Old questions, for the architect (not design text).** "From when can people count on what is public?" D60.
"Is a half-built world left?" D73: no. "What does a change mark, and how far does a check reach?" Built (#385, #386,
#387, #392); the design draft on #531 still waits for a yes, and #410 is question 3. The room question is now
question 4. Question 1 also covers change control's question 7 and question 3 of `nexus_rooms.md`.

## Evidence

Source read at 3bbc85fd1 (0.2.8439). Under `aether/`, `crystallizer/`, `nexus/` and `utilities/` it is as at
d9e5b1b03. Paths are under `src/melder/`. Each bug id has its own proof in `bug_report.md`.

- Signed marks: `decisions/INDEX.md` for D numbers; "Where Melder stores things" in `src_architecture_design.md`
  (#488); #209, note of 2026-12-19 21:34Z (worlds made outside a load); the 2026-11-07 task
  `spellframe_ambiguity_validation_check` and its epic (one world); the D64 note of 2026-12-29 (#492).
- Main parts: each component's purpose in `src_components.md`, and the ten drafts.
- Uses table: imports between parts mapped from today's source, each draft's "Used by, and uses", and
  melder_design_eng's tables on #398. Calls through held references weren't all traced. Added since the first draft:
  `aether/conduit/creations/release_managed_spell.py:127`; `aether/conduit/conduit_ward/transfer/
  transfer_of_ownership.py:1063`; `aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py:783`
  and `transaction_manager/transaction_mediator.py:377, 525`; `aether/spellbook/spell_compiler/spell_analyzer/
  strategies/spell_occurrence_graph_analyzer_strategy.py:508`; `crystallizer/crystal_loader_system/
  restore_engine.py:3398`; `nexus/rift/command_system/capability_command_system.py:515`.
- Writers, under `aether/`: 1 `conduit/conduit_ward/transfer/transfer_of_ownership.py:1553, 2122, 2348, 2420`.
  2 `conduit/conduit.py:738, 2903-2908, 3143, 3190`. 3 and 6 `spellbook/spellbook.py:10954-10975`. 4 the hydrators,
  such as `spell_compiler/.../solo_hydrator.py:162`. 5 `conduit.py:415, 422, 2660-2669`. 7 `spellbook.py:1828,
  1891, 8400, 8405`. 8 `conduit/meld/meld.py:1219-1269`, `compiler_phase_5.py:217`, `transfer_of_ownership.py:
  1612-1624`. 9 `aether.py:1923-1927`. Nexus's write went with 444b88986.
- Writers not in `hld.md`: `conduit_ward.py:3512`, `spellbook.py:8472, 8886`; `crystallizer/crystal_loader_system/
  restore_engine.py:2519, 2542, 2712` and `graft_runner.py:337, 520, 545`; `conduit.py:7417, 7462`;
  `conduit/conduit_cluster.py:1315, 1394, 1433`, `aetheric_frame/conduit_cloud.py:1009-1014`;
  `compiler_phase_3.py:1838`; the pool: `meld_creations.md`; spell spaces: `conduit.py:802, 1608`.
- The load's private calls: `restore_engine.py:2287, 2520, 2712, 3263, 3398, 3626, 3651, 3792`.
- Worlds: `conduit_ward.py:978`. Parked version: `spellbook.py:5963`. Root end: `conduit/conduit.py:225`. Claim
  modes: `.../embargo_manager/embargo_manager.py:331-350`; a change's claims end with it: `change_control.md`. Wait
  limit: `aetheric_frame_configuration.py:128`. No meld claim: no call of the plane under `conduit/meld/`,
  `creations/` or `spell_space/`. Load's wait: `aether.py:1766-1793`, `transaction_mediator.py:525`, and the run p26
  of `coverage/crystallizer_load_2.md`.
- Ids settled anew: `aether.py:2842-2907`, and the run p03 of `coverage/aether_and_package.md`. Address case: the
  runs of `binding_spellbook.md`.
- Scope ends: `conduit/conduit.py:706-745, 913-1002`; `aetheric_frame/aetheric_frame.py:364-425`; a second cleanup
  and a call after an end: the runs of `foundations.md`. `with`: `conduit.py:1973`, `spell_space.py:230`,
  `spellbook.py:1011`, `aether.py:549`, `aetheric_frame.py:536`.
- Threads: the only `Thread(` call is `utilities/synchronization/phase_scheduler.py:716`; time limits 727-764 and
  898-958. Room threads: the runs of `nexus_rooms.md`.
- Errors: the project's Python rules. Logging off: `aether/aether_utility_system.py:
  126`. Sandbox: `docs/expert/agent-rooms.md:107-108`. Sharing as a pull: `hld.md`, section 3.
- pip: `pyproject.toml:71-73`. #506 repaired: `utilities/caching_system/asset_cache.py:193`.
