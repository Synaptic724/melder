# Change control: draft for the whole design (#663)

**Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
already; lines marked *recovered* are not.

## For src_architecture_design.md

### Main parts

- **DevOps Control Plane** owns, for one world, what is valid, what owes a check, what is broken and what was changed,
  what each class depends on, the mirror of what is live and linked, and the creation gates that hold melds back. It
  tells a meld whether checks come first, and an agent what needs repair.
- **Transaction Admission Plane** owns the open changes of one world and their claims. A claim is a change's hold on a
  thing that it needs. Changes that need different things run side by side. One that needs a thing held in a way that
  conflicts waits, in no promised order, and is refused past the limit.
- **DevOps Information Strategies** owns a set of read-only questions about the mirror, such as what a conduit is tied
  to, and how often each was asked. Nothing in Melder asks them today.
- **Aetheric Mediator Plane** owns the claims above the worlds. It keeps a load apart from the creation of the worlds
  that the load holds.

### Who may use what

- **DevOps Control Plane.** AethericFrame owns it. The Aether, Spellbook, Binding Pipeline, SpellCompiler, Conduit,
  SpellSpace, ConduitWard, ConduitCluster Auto-Sharing, Meld, MutationResearch and the rooms of Nexus use it. The one
  thing it writes into a Book is the flag "a check is owed". (*recovered*, read)
  - Melder opens and closes incidents itself (D25).
  - An agent reaches incidents and owed checks through its room (D27). A Conduit has no public call for incidents
    (D27). Its `validate_resolution()` does check every class of its Book that is marked or broken, the owed checks
    among them (*recovered*, read).
- **Transaction Admission Plane.** Spellbook, Conduit, ConduitWard and ConduitCluster Auto-Sharing use it.
  AethericFrame sets its wait limit, and the Aether counts its open changes before a load. The Crystallizer and
  Nexus reach it only through public calls of a Book or a conduit, and a user may open a change with
  `transaction(...)` on either. It uses the DevOps Control Plane's mirror and gates, and the Aether's load gate.
  (*recovered*, read)
  - `cleanup_spell` doesn't go through it (D2, D23). No meld does (*recovered*, read).
  - It claims no spell ids (D7).
- **DevOps Information Strategies** reads the mirror, and nothing else. No part of Melder and no room command runs
  them. A program that finds a world can (*recovered*, run).
- **Aetheric Mediator Plane.** The Aether uses it for a new world, and the Crystallizer for a load. It doesn't depend on
  the Aether (D24), and uses no other part (*recovered*, read). A program can reach it as `Aether().aetheric_mediator`,
  which is marked internal (*recovered*, read).

### What holds everywhere

- The admission plane keeps changes apart, and no new lock does (D23). *Not kept today:* with changes after conjure
  switched off, a check runs beside a notch.
- Melder remembers who changed what, and why, in each world (D26). Not all of that is built yet.
- Melder doesn't manage agents. When the changes of two agents collide, that is theirs to settle, and Melder says what
  was left broken (D2). *Not kept today:* a fault that only the plan step finds (B22) and a bind inside `except`
  (B20) leave broken things unsaid.
- Above the worlds, a claim belongs to an identity: one actor on one thread (D22). Inside a world, a claim belongs to
  the change that took it, and ends with it (*recovered*, read).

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

## For src_components_design.md

### Component: DevOps Control Plane

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** knows, for one world, what is valid, what owes a check, what is broken and what was changed, and what each
  class depends on. It keeps the mirror of what is live and linked, and the creation gates. It decides whether a Book's
  melds must check first; the checks give the verdicts (*recovered*, read). It repairs nothing, and doesn't manage
  agents (D2).
- **Promises:**
  - A change marks the spell, and the next meld reads the mark. There is no list of work to do (D35).
  - A Book has one flag for "a check is owed" (D34). It's also up during a late bind's window (*recovered*, read).
  - In a dynamic world, every broken spell has an incident, and the root cause has one that the others point to.
    Melder opens and closes them. An automatic world has none (D25).
  - A failed late bind or notch stands, and has its incident (D13, D14, D25). So does what a failed transfer couldn't
    take back (D16).
  - Each class that takes what a cleanup removed owes a check, and is listed (D20; signed, #387). The class's next
    passing check closes its incident (signed, #387). What is built further up is marked, not listed (*recovered*, run).
  - The last 256 changes of each world, and its latest 256 closed incidents, are kept in memory (D26). An open incident
    is never dropped (*recovered*, read).
  - Agents reach it through their room: a capability or a codegen room, for the conduits that its Rift gives (D27).
    `devops_list_incidents` reads. `devops_validate_pending` runs the checks of the "owes a check" incidents; other
    marked classes are checked at their next meld or by `validate_resolution()`. A room has no command that opens,
    closes or labels an incident; the checks that it runs open and close them (*recovered*, run).
  - A change that the plane admits leaves one record, also when it failed; a check leaves none (see Details).
  - Not promised: incident numbers that are unique across worlds, and anything reached through a found world. There a
    program gets the live incidents, which it can label and close (*recovered*, run).
- **What people see:** with no check owed and nothing broken, the flag is down, and no incident is open but one that
  points to a cause or owes a repair. A healthy late bind or notch of a class that can be built leaves an incident
  until its check runs (*recovered*, run). The meld that finds a class broken names the incident and its Book, but not
  for a fault that only the plan or blueprint step finds (B22, B25); later melds raise the reasons without naming it
  (*recovered*, run).
- **Always holds:**
  - Only this part writes a Book's flag, from the open reasons, in one step with the change to them (*recovered*, read).
  - Incidents give no verdict and set no flag. A meld that reports a failure reads them, to see whether a cause already
    has one. Change records decide nothing, and no meld reads them (*recovered*, read).
- **Threads** (D62, D63): one of each for a world, for every thread. Each store guards its own data (the gate register
  by single steps). Reads of records, and a room's reads of incidents, give frozen copies (*recovered*, read).
- **Cleanup** (D57, D64): it holds the verdicts, incidents, records, gates and mirror. A root's end closes the gates of
  its conduits and of its own Book's spells (never a lender's) for good, gives the melds inside one second, and goes on
  with a warning (D21; which gates *recovered*, read). The world ends this part after its conduits and clusters:
  verdicts, incidents, the admission plane with the records, flag and gates, then the mirror. A removed index takes its
  verdicts and gate along, and its incidents close (*recovered*, read). Afterwards conduits refuse clearly, and parts
  held from before raise, some with an `AttributeError` (*recovered*, run).
- **Used by, and uses:** used by AethericFrame, which owns it, the Aether, Spellbook, Binding Pipeline, SpellCompiler,
  Conduit, SpellSpace, ConduitWard, ConduitCluster Auto-Sharing, Meld, MutationResearch and Nexus rooms. Uses the
  Transaction Admission Plane, which it owns, and reads Spellbook, Binding Pipeline and SpellCompiler. Into a Book it
  writes only the flag.
- **How we'll know:** one mark and one next-meld check per change; flag up and down around each reason; one incident
  per cause, with pointers, none in an automatic world; the failed bind, notch, transfer and cleanup each listed; a
  healthy late bind's incident closed by its check; 256 kept; rooms list only their conduits; one record per change,
  none for a check or a refused request; a root's end with a meld inside; nothing left after a conduit and a world end.
- **Known differences:**
  - D26 isn't built in full. Only a notch records why, a bind doesn't name its spell, and no room command and no call
    meant for programs reads the records. Creating a cluster, a new link policy and the links that a root's end cuts
    leave no record (#371). Nor does deleting an empty cluster.
  - D34: an incident that owes a repair after a failed transfer, or points to a cause, can be open with the flag down
    (#475; open question 6).
  - D20: a lender's end, or a loan given back or severed, lists nothing for the borrower's classes (run; B44).
  - D2, D13, D14, D25: a fault that only the plan step finds resolves the incident, and the class can't be melded
    (B22). A late bind inside `except` gets no incident until a meld (B20).
  - D35, D62: a late bind that lands during a class's check can have its mark overwritten by that check, and
    `validate_resolution()` doesn't repair it (run, in a forced order; B1).
  - D62: a meld that meets a late bind of what it takes can be refused as broken, with an incident, although the next
    meld builds it (run; B2; open question 2).
  - D13, D14, D25: a fault that the wiring step refuses, such as a `SpellMap` default on a definition-only class with
    an `override`, opens no incident and marks nothing broken; such a notch is undone (run; B6).
  - D25: a cycle closed by a late bind marks only one of its classes (run; B25).
  - D21: a root's end waits as long as a rebuild of one of its spells does (30.5 seconds in a run), and stops waiting at
    once when one of its children ends for good during the wait (run; M14).
  - D57, D64: a conduit's check hook (which keeps its Book), map of roots, failed-transfer notes and the mirror's notes
    of its changes outlive it until the world ends, as does a retired version's view. The verdicts are ended twice,
    and replaced parameter records are left to their readers, as #209 decided before D57 (run and read; B3, B14).
  - D59: checks, melds and transfers set verdicts on this part's objects, the flag goes into a Book through a private
    method, a commit reads private data of other parts, Nexus reads the topology through a spell's private field, and
    a found world reaches the mirror's writing calls (read; no ticket).
- **Made with:** the methods of the whole system (D59, D61, D63). Verdicts and marks for each index, a flag for each
  Book, a gate for each conduit and spell index, bounded lists in memory, frozen records.
- **Details:** "Details: DevOps Control Plane", at the end of this draft.
- **Why:** `decisions/INDEX.md`, D2, D13, D14, D16, D20, D25, D26, D27, D34 and D35; #209, #372, #380, #386, #387,
  #475, #529.

### Component: Transaction Admission Plane (Scope Acquisition)

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** decides which changes of one world may run at the same time: conjure, bind, link and unlink, borrow and give
  back, block and whitelist, cluster changes and leader elections, transfer, notch, index moves and checks of a Book.
  It writes the record of each change that it admits, but for a check. It doesn't make or undo a change, takes no
  claim for a meld (*recovered*, read), and doesn't keep two agents apart at a cleanup (D2).
- **Promises:**
  - Every request ends in one of three ways: it gets in, it waits, or it's refused with who holds the place (D23).
  - The wait has the world's limit, 30 seconds unless set. Set to infinity, it has none at a claim, but while a load
    runs the change raises `OverflowError` at once. A refusal names what was blocked and the ids of the changes that
    hold it (*recovered*, run).
  - A change gets all of its claims or none (*recovered*, read), and a start that fails after taking them gives them
    back (signed, #564).
  - A check of a Book and a change that claims the Book don't run side by side, except where changes after conjure
    are switched off: there a check claims nothing. While a late bind compiles, binds go on, and only a check waits
    (*recovered*, run; #531).
  - While a load runs, a change that another thread starts waits, in every world, and is refused past the limit. One
    that already waited when the load began, and `cleanup_spell`, aren't held back (*recovered*, run; in part read).
  - Bind windows, and calls that join an open window: see Details.
  - A notch closes the gates, waits up to 30 seconds for the melds inside, changes, and opens them (D18). The gates are
    those of the conduits it touches, and open again on every way out; an unelection does the same (*recovered*, read).
  - A change made from inside a constructor that would have to wait for that meld raises at once, and the error says
    why (signed, #473).
  - Not promised: an order among waiting changes, the claim names that errors print and `scope_keys` takes, or that a
    window claims what is later done inside it; `scope_hashes` does nothing (*recovered*, read).
- **What people see:** while waiting, the call blocks. A window, bind, link, transfer or notch that isn't admitted
  raises a `RuntimeError`, and nothing of it has changed (*recovered*, read). A call that lends can raise after its
  change committed, and the loan stands (*recovered*, run). A world that forbids a kind of change refuses it at once,
  but "no changes after conjure" doesn't stop a notch, an index move, a lending change, a new link policy,
  `validate_resolution()` or `upgrade_to_normal()` (*recovered*, run; adding to an index read; B4). A notch or an
  unelection also opens a gate that the program closed with `disable_meld()`, and the paused melds run (*recovered*,
  run). A window that is never ended keeps its claims until the world ends, and every later load fails (*recovered*,
  run).
- **Always holds:**
  - An exclusive claim is never held by two changes, and nobody waits for a claim while holding a lock of this part
    (*recovered*, read).
  - No meld takes a claim (*recovered*, read). Slower binds are fine, so that melds stay fast (D18, D23).
- **Threads** (D62, D63): one for a world, for every thread; claims, open changes and records sit behind locks. A thread
  may have several open windows, each with its own claims, and only that thread can end them (*recovered*, read).
- **Cleanup** (D57, D64): it holds the open changes and their claims, and borrows the mirror, the load gate and the
  record list. A change releases its claims when it ends, well or not. The DevOps Control Plane ends this part: open
  changes are dropped, neither finished nor undone, and then the claims, which wakes whoever waits (*recovered*, read).
- **Used by, and uses:** used by Spellbook, Conduit, ConduitWard, ConduitCluster Auto-Sharing, AethericFrame (its
  limit), the Aether (counts open changes) and, through public calls, the Crystallizer, Nexus and users. Uses DevOps'
  mirror and gates, and the load gate. `cleanup_spell` stays outside (D2), and so do melds (*recovered*, read).
- **How we'll know:** in, wait or refusal naming the holder; all claims or none, also after a failed start; two
  unrelated changes at once; a check beside a bind and a notch; a load holding others back; a bind in an `except` block
  and a failed window: checked, marked, lent; a window inside another kind's; a refused joined call; one end by the
  owning thread; gates open after a failed notch; a paused conduit and a new child beside a notch; no claim left over.
- **Known differences:**
  - D13, D35, D78: a late bind made while the thread handles an exception counts as failed: it isn't checked in the
    same call, marks nothing, and what research can't record doesn't raise (run; the last read; open question 1).
  - The owner's direction of 2026-12-20 (#209) has `validate_resolution()` repair what a failed window left untold. It
    looks only at marked classes, so it doesn't (run; S7).
  - D23: a joined call claims nothing that it touches beyond its own conduit, and a cluster or lending change claims the
    members and links that it saw before it waited (run; B10, B32).
  - D23: a conduit's window of a kind other than bind, link, unlink or transfer joins whatever window its thread has
    open. When the kinds differ, leaving it raises and the outer window stays open with its claims; so does a joined
    call that is refused while it claims more. A cluster share, strip or refresh, also through an unblock or whitelist,
    inside a window of another kind leaves that window open after its block (run, in part read; B28, B29; question 4).
  - D18, D26: a `notch_spell` inside a hand-opened notch window joins it: no gate closes, and its record names no
    spell, index or reason (run; B27).
  - #473: a bind or link from a constructor doesn't raise at once when another thread's notch waits for that meld: both
    wait until one gives up at the limit (run; #516).
  - D17: a notch holds new melds of other spells on the conduits that it closes, as long as it runs (run; #439).
  - D62: a child conduit made while a notch or an unelection waits isn't held (run; B33), and an index move or a
    transfer doesn't pause running melds (#410).
  - D62: a thread that waits for a change while the Aether is cleaned up gets an `AttributeError` about an internal
    field, not a clear error (run; A4).
  - D57, D64: an ended window is left to Python (read; B14).
  - D59, D61: who claims what, and who pauses melds, have more than one owner; conduits and Books build or read claim
    names themselves; the Aether counts open changes through a diagnostic read (read; no ticket).
  - D23: with changes after conjure switched off, a check claims nothing, so a notch runs beside it (run).
  - A cluster share or strip that isn't admitted in time is skipped, and the call returns as if done (F50).
- **Made with:** the methods of the whole system (D59, D61, D63). One claim table for a world, all or nothing, waiting
  outside it. A class plans each kind of change that Melder opens itself; cluster shares and most hand windows use none.
- **Details:** "Details: Transaction Admission Plane", at the end of this draft.
- **Why:** `decisions/INDEX.md`, D2, D7, D13, D14, D18 and D23; #209, #361, #372, #473, #483, #531, #564.

### Component: DevOps Information Strategies

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** answers questions about one world from the mirror, when a caller asks: which changes are open, what a cluster
  reaches, what a conduit is tied to (which a transfer from it could touch), a summary of the world, and whether the
  mirror agrees with itself. It decides nothing and changes nothing (*recovered*, read).
- **Promises:**
  - A built-in check answers with ids, names and numbers, and no live object, so an answer may be kept
    (*recovered*, read).
  - An answer is put together from several reads of the mirror, so while changes run, its parts can come from different
    moments. Only the audit reads in one go (*recovered*, read).
  - Every answer but the audit's says how old the reported facts under it are. A failed change, and what happens
    outside a change, don't renew them (*recovered*, read).
  - Asking for a check that doesn't exist raises `NotImplementedError`. One that needs an id or an axis raises
    `ValueError` without it. A run that fails isn't counted (*recovered*, run).
  - Nothing runs a check by itself. Who wants one pays for it (*recovered*, read).
  - A program that finds a world can run the checks, add one, or replace a built-in one by its name, for every caller in
    that world. Nothing checks what it adds (*recovered*, read; running them run).
  - Not promised: that the mirror matches the live world. The audit compares the mirror with itself only
    (*recovered*, read).
- **What people see:** nothing, unless a program runs a check. No part of Melder and no room command reaches them
  (*recovered*, read).
- **Always holds:** a built-in check only reads the mirror (*recovered*, read).
- **Threads** (D62, D63): one catalog for a world, for every thread, with no lock. The checks keep nothing between two
  calls (*recovered*, read).
- **Cleanup** (D57, D64): it holds the checks and their counts, and borrows the mirror. It has no cleanup of its own:
  the mirror drops it when the world ends (*recovered*, read).
- **Used by, and uses:** used by no part of Melder. Uses the mirror of the DevOps Control Plane, by its reading calls.
- **How we'll know:** each check on a known world; ids only; the age shown; an unknown name and a missing id; nothing
  changed by a run; counts right with several threads.
- **Known differences:**
  - D62: when several threads run the same check at once, its count can come out too low (run; B16).
  - D64: it has no cleanup, and what it holds is left to Python (read; no ticket).
- **Made with:** the methods of the whole system (D59, D61, D63). A list of checks by name, each a class without state.
- **Details:** "Details: DevOps Information Strategies", at the end of this draft.
- **Why:** not on record. #433 looks at these objects.

### Component: Aetheric Mediator Plane

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** decides which changes above the worlds may run side by side: creating a world, loading a checkpoint and
  loading a formation. It builds and loads nothing itself (*recovered*, read). It stands above the planes of the worlds,
  and doesn't replace them (D24).
- **Promises:**
  - A claim belongs to an identity, one actor on one thread. A call inside its own open change joins it. A call of
    another identity gets in only when it names that change (D22). A call from another thread is refused even then
    (*recovered*, run).
  - A joined call never waits: it gets its claims at once, or is refused. It's also refused when it needs a stronger
    claim on something that the change already holds (*recovered*, read).
  - What a joined call adds stays until the whole change ends. A change is committed from its outermost level only;
    failing it from any level ends it and frees its claims (*recovered*, run).
  - A load keeps its claim as long as it runs (D37).
  - Finding a world that exists never waits. Creating one on another thread waits for a load, 30 seconds at most, and
    is then refused (D37).
  - A formation load given no target world holds every world, even when the saved formation names one (signed, #209).
    A load's worker threads create its worlds without a claim of their own; the load's claim covers them (signed, #209).
  - Loads run one at a time. A load that holds every world waits for the creations under way, 30 seconds at most, and
    is then refused (*recovered*, run).
  - A change waits at most 30 seconds for its claims, and nothing configures that. A waiting change tries again at each
    release, and at least once a second. Every way a change ends releases its claims (*recovered*, read).
  - Not promised: an order among waiting changes; the claim names that refusals show, such as `world` and `frame:shop`;
    anything across processes, since claims live in one process's memory (*recovered*, read).
- **What people see:** while a load runs, creating a world that the load holds blocks. A refusal is a `RuntimeError`
  that names what is held and by whom, and nothing was built. A call that needs a new world, such as Nexus creating
  one, and waited while a load made it raises that it exists; a Spellbook that names it gets that world. When the
  Aether is cleaned up, whoever waits gets an error (*recovered*, run).
- **Always holds:**
  - A request gets all of its claims or none, and a claim never blocks its own identity (*recovered*, read).
  - It doesn't depend on the Aether (D24), and on no other part (*recovered*, read).
- **Threads** (D62, D63): one for the process, for every thread; claims and open changes sit behind locks. Each thread
  has its own open changes. Only joining checks the thread: code on another thread that holds an open change can end it.
  Melder's two callers use a change only on its own thread (*recovered*, run; the callers read).
- **Cleanup** (D57, D64): it holds the claims, the open changes and a few facts about them. An identity belongs to its
  caller, who ends it only after the changes that hold its claims have ended (*recovered*, run). The Aether ends this
  part early, before the worlds, so that whoever waits wakes up: what borrows goes first, then the open changes, and the
  claims last. Open changes are dropped, neither finished nor undone (*recovered*, read). While the Aether ends,
  creating a world is refused; afterwards a new Aether, with a new plane, serves (*recovered*, run).
- **Used by, and uses:** used by the Aether and the Crystallizer. A program can reach it as
  `Aether().aetheric_mediator`, marked internal; a claim taken that way holds back loads or new worlds like any other
  (*recovered*, read). Uses only Melder's shared helpers (*recovered*, read).
- **How we'll know:** join by the same identity, refused across threads; a nested call that never waits; a failure from
  an inner level; the load's claim from start to end; a birth that waits, then is refused; another world born beside a
  targeted load; finding a world that never waits; no import of the Aether; waiters woken and claims free at the end.
- **Known differences:**
  - D22: every world created outside a load is claimed under the Aether's one identity, whatever the thread. Two at once
    share their claims, and the first to end releases both, so a load can start while the other world is still being
    made. Kept as it is by the owner on 2026-12-19 (signed, #209).
  - D37: a load into one named world holds that name only, so any other world is created at once (run; open question 5).
  - D57, D64: a finished change is ended by nobody, and one ended from another thread stays on its opening thread's
    list (run; B14, B18).
  - D62: a world creation that the end of the Aether overtakes fails with an `AttributeError` about an internal field
    (run; A4).
  - D59: the Aether writes the input name of the world-creation plan itself, so a rename there would change what
    creations claim, without an error (read; no ticket).
- **Made with:** the methods of the whole system (D59, D61, D63). A claim table of its own, with the same three kinds of
  claim as in a world, and one class for each kind of work. Plans for five more kinds of work, a list of subsystems, and
  undoing a failed change or leaving it in place are there; nothing uses them (*recovered*, read).
- **Details:** none.
- **Why:** `decisions/INDEX.md`, D22, D24 and D37; the owner's direction of 2026-07-31 for a light plane that the
  Aether hosts; #209 and #382.

## Details: DevOps Control Plane

Verdicts and marks:

- One structural verdict for each spell index, shared by its versions, and resolution verdicts for each version in each
  root conduit. A lesser conduit uses its root's (*recovered*, read).
- A class never checked counts as owing a check. A version that is bound, notched to or transferred is checked again in
  each conduit before it is built there (*recovered*, read).
- A class that arrives or leaves marks what it can break or free, as its Book sees it: the classes that take something
  by its names (collections, single inputs, waiting inputs), the classes built on it, also through a `SpellContract`,
  and what is built on those, in any Book. Above a borrowed class, only what the borrower sees is marked. A committed
  change also marks what collects or waits under a bound name (*recovered*, read).
- A definition-only class never holds the flag up (*recovered*, run).
- Nothing marks a conduit's "dirty roots" today, so that branch of the meld's check never fires (*recovered*, read;
  #297).
- While a Book's flag is up, every meld of the Book takes the slower path, and only what is marked is checked. A marked
  class that nobody melds keeps the flag up until a check of it runs, such as `validate_resolution()`
  (*recovered*, read).

Incidents and records:

- An incident says what is wrong or owed: its kind and severity, the Book, index, spell ids and conduits, the change or
  check that found it, the failure when there is one, the incident that it points to or those that point to it, how
  often and when it was seen, and when and why it closed (*recovered*, read).
- It is open, acknowledged, suppressed or resolved. A label changes nothing that Melder decides, and a resolved incident
  can't be labelled (*recovered*, read).
- A spell index has at most one open incident in a Book of the kinds "broken", "broken because of another" and "owes a
  check". A repeat stays on it, and a failed check turns "owes a check" into "broken", or "broken because of another",
  under the same number (*recovered*, read).
- An incident closes by itself when its spell has nothing left to check in its Book, or leaves the Book or the world.
  Two kinds wait longer: one broken because of another closes with that one, and one that owes a repair after a failed
  transfer closes only when its spell leaves. A closed one stays closed (*recovered*, read).
- A Book's list has the open incidents first, then the labelled ones, then the closed ones, oldest first in each
  (*recovered*, read).
- An incident belongs to the Book that owns the spell, but a meld's resolution failure is filed under the Book that
  melds, which for a borrowed spell is the borrower (*recovered*, read).
- A change record holds an id of its own, the kind, who made it (a Book, a conduit or a cluster), the Book and conduits
  named, the spell or index where one is named, a notch's reason, the outcome and the time (*recovered*, run). Deleting
  a cluster with members, and the end of a root in a cluster, leave a cluster-leave record (*recovered*, run).
- A change that the plane admits leaves one record. A check leaves none, and neither does a request that isn't
  admitted. A `cleanup_spell` that a world's switch refuses leaves none; one refused later, and a change refused at
  its start after it was admitted, leave one, marked failed or aborted. Such a mark doesn't say that nothing changed
  (*recovered*, run).
- When an incident can't be recorded, the call's own error is still raised, with a note, or the failure is logged
  (*recovered*, read).

Gates:

- It keeps a creation gate for each conduit, and in a dynamic world one for each spell index in use (*recovered*, read).
- It doesn't decide which melds a change holds: each change names the conduits that it pauses (*recovered*, read).
- A change that pauses several conduits closes all their gates before it waits, and waits once, 30 seconds in all. A
  thread that is inside one of them gets into the others (*recovered*, run for one conduit; several read).
- Registering and looking up a gate takes no lock; each gate guards its own state (*recovered*, read).
- A conduit ends its gate, a Book ends a spell's gate when its index ends, and the world ends what is left
  (*recovered*, read).

What a check learned about a class's parameters:

- It is handed to readers. A record that is replaced or removed is left to them, because a reader may still hold it;
  the world's end cleans those that it still holds (signed, #209).

## Details: Transaction Admission Plane

- A claim is exclusive, shared, or "adding to". Changes hold one thing together only when all hold it shared, or all add
  to it (*recovered*, read).
- Conjure, a notch, an index move, a transfer, a check, a cluster share and a window opened by hand for a kind other
  than bind, link, unlink or transfer need a Book to themselves. A bind needs its Book's conduit to itself, so the binds
  of one conjured Book take turns (*recovered*, run for the binds; the rest read).
- `cleanup_spell` claims nothing: it waits for a running check for ten seconds at most, then goes on (*recovered*,
  read).
- On one thread, a change of the same kind by the same Book or conduit joins its open window (*recovered*, read).
- A bind window ignores `success=False`: the error in flight decides whether it failed (signed, #209). Any exception
  that the thread is handling counts, also one that never leaves the window; conjure reads it the same way
  (*recovered*, run).
- When a bind window ends in an error, what it bound stays and gets no check (the owner, 2026-12-20). Nor is it lent,
  and what takes it isn't told (*recovered*, run; the lending read). Its first meld still checks it (*recovered*,
  run; #209).
- Claims hold within one world. Only a load makes a change wait on account of another world (*recovered*, read).
- The limit counts once at a load's gate and again at the claims, so a change that meets both can wait twice as long.
  The wait at the creation gates is 30 seconds, whatever the world sets; past it, the change raises and the gates open
  again (D18 for the notch; *recovered*, run).
- Every release wakes all waiting changes, and each also tries again at least once a second. Any of them can get in
  first (*recovered*, read).
- A window that widens later gets the new names at once or is refused, and never waits for them. A name that it holds
  already keeps its mode (*recovered*, read).
- A single borrow, an index borrow or give-back, and borrowing all or stopping it open their own change when no window
  is open. Giving back one spell, the bulk calls and removing a root need an open link or cluster window that names the
  conduits concerned. A contract call inside any other kind of window is refused (*recovered*, read).
- Work that a change leaves for later runs once for each Book, after the change has committed and freed its claims; a
  change that aborted leaves none. When that work raises, the call raises although the change stands, and the work left
  after it doesn't run (*recovered*, run; the last read).
- A change that waits for a load when the Aether ends stops waiting, without being refused there. Not promised: what it
  meets next (*recovered*, run at the load's gate).

## Details: DevOps Information Strategies

- "Fresh" means that every region looked at has a report no older than asked. It is also true when it looked at none.
  An unknown cluster gets an empty answer, not an error (*recovered*, run).
- The transfer view lists the conduit's Book, that Book's other conduits, the conduits it lends to or borrows from
  directly, and the ids of its clusters, not their other members (*recovered*, run).
- The activity view takes one of: who (kind and id), an admission key ("scope:..."), or a kind of change, the first
  given in that order. The short key form "<kind>:<id>" finds nothing (*recovered*, run).

## Evidence

Paths are under `src/melder/`. "dev_ops" is `aether/aetheric_frame/dev_ops`, "ccm" its `change_control_manager`, "tm"
`ccm/transaction_manager/transaction_mediator.py`, "str" `ccm/transaction_manager/strategies`, "am"
`aether/aetheric_mediator`, "sync" `utilities/synchronization`. Lines are at 0.2.8438; a few come from the readers and
weren't opened again. "p..." names a small probe of the #663 readers (admission_1/2, devops_1/2, checks_1/2,
sync_and_containers) or of this draft's first writer.

**Architecture lines**

- Who uses DevOps: `aether/aether.py:1772-1782`, `aether/conduit/conduit_cluster.py:1654`,
  `aether/conduit/spell_space/spell_space.py:800-803`, `mutation_research/mutation_research.py:1535-1537`.
- The flag is written only at `dev_ops/risk_manager/risk_manager.py:449` and `:1263` (grep).
- `validate_resolution` and the room doors: `aether/conduit/conduit.py:7724-7755`, `8206-8245`, `8386-8433`.
- Wait limit set and changes counted: `aether/aetheric_frame/aetheric_frame.py:950-954`, `aether/aether.py:1766-1795`.
- Checks through a found world: `aether/aetheric_frame/aetheric_frame.py:602-635`,
  `dev_ops/devops_information_registry.py:373`; run devops_1 p4/p13, devops_2.
- Mediator: built at `aether/aether.py:255`, exposed at `:860`; `am` imports only `melder.utilities` (grep).

**DevOps Control Plane**

- Flag rule, window reason, definition-only: `risk_manager.py:1214-1299`.
  Slower path: `conduit/meld/conduit_meld.py:584`.
- Incident kinds, one per key, label and close rules, 256: `dev_ops/incident_manager/incident_manager.py:36-70`, `135`,
  `695-846`, `1181-1268`. Pinned to the melding Book: `conduit/meld/meld.py:2726-2730`.
- Cleanup incidents: `aether/spellbook/spellbook.py:6422`, `7388-7470`; #387 plan and completion of 2026-12-31.
- Late bind incidents and wiring faults: `spellbook.py:7174-7260`, `4719-4749`; run checks_1 p9, p20.
- Rooms run only "owes a check" incidents: `conduit.py:8435-8582`. Live reads: `incident_manager.py:372-428`, records
  `847-904`; `incident.py:518-598`. Held parts after the end: run devops_1 p4, devops_2.
- Records: `tm:1226-1317`; `cleanup_spell`'s own `conduit.py:7247-7290`; run admission_1 p_records, p_rootend.
- Cluster deletion records a leave: `conduit/conduit_cluster.py:374-457`, `570-575`.
- Meld errors name the incident once: `meld.py:1579-1590`, `2565-2655`. Causes read: `meld.py:2774-2806`.
- Dirty roots: no caller of `notify_spell_changed` but its alias (grep), #297.
- Gates: `sync/creation_gate_controller.py:408-519`, `720-795`, `898-966`; `sync/creation_gate.py:246-303`, `648-684`.
  Rebuild holds the gate: `conduit/meld/creation_context/creation_context_rebuild.py:101-116`; child ending:
  `conduit.py:1076-1127`; run sync p4, p8.
- World end order: `aetheric_frame.py:390-437`, `dev_ops/dev_ops_manager.py:224-229`, `ccm/change_control_manager.py`
  `325-350`. Parameter records: `dev_ops/spell_system_states/spell_system_states.py:285-296`, `1625-1638`; #209,
  decisions of 2026-12-20.
- Lost mark: `spell_compiler/phases/compiler_phase_4.py:150-168`, `dev_ops/spell_system_states/spell_system_state.py`
  `748-804`; run checks_1 p8, devops_2. False refusal: `meld.py:1663-1707`; run devops_2. Late cycle: run checks_2
  p09-p14, p35.
- Hooks and maps kept: `compiler_phase_5.py:628-682`, `ccm/change_control_manager.py:1448`; run checks_1 p7,
  admission_1 p_worldend. Mirror notes: run devops_1 p16.
- Reads of others at a commit: `ccm/change_control_manager.py:692-833` (admission_1, read).

**Transaction Admission Plane**

- Wait, slices, error: `tm:1440-1510`; limit checks `aether/aetheric_frame/aetheric_frame_configuration.py:1164-1176`.
- All or nothing and give back: `tm:546-555`; `ccm/embargo_manager/embargo_manager.py:385-457`; #564.
- Modes and derived claims: `embargo_manager.py:332-350`, `876-912`; bind `str/bind_transaction_strategy.py:230-302`;
  check `str/validate_transaction_strategy.py:99-114`. Widening: `embargo_manager.py:607-680`.
- Load gate asked once per new change: `tm:520-528`; `sync/load_gate.py:450-490`, `200-220`; run admission_1
  p_loadgate.
- Owner thread: `tm:966-971`. Joins: `tm:498-518`, `1680-1690`; `conduit.py:3768-3901`; cluster windows go this way,
  such as `conduit_cluster.py:2041-2050`; run admission_1 p_crosskind, p_share_in_window, p_widen.
- Failed windows: `tm:793-847`; `spellbook.py:6704-6731`, `7072-7092`, `10763-10772`; run admission_1 p_except,
  p_failed, p_waiting, p_conjure_except; #209 decisions of 2026-12-20 (side finding (1), and the aborted window).
- `validate_resolution` looks at marked classes only: `conduit.py:7991-8019`, `8206-8245`.
- Notch gates: `str/notch_transaction_strategy.py:279-333`; `dev_ops/conduit_lineage_gate_ops.py:199-248`;
  `creation_gate_controller.py:720-827`; `conduit.py:5399-5441`; run sync p5, p7, p10; admission_1 p_notch_join.
- Inside a constructor: #473, plan of wave 2 (point 2), signed 2026-12-29; #516.
- Posture: `conduit.py:1785-1876`, `3788-3796`; run admission_1 p_posture.
- After release: `tm:987-998`, `1024-1036`; `ccm/transaction_manager/transaction_session.py:487-532`; run admission_1
  p_after, admission_2.
- Contract calls: `conduit.py:8652-8750`, `8850`, `8977`, `9140`, `9475`, `9558`, `9644`, `9739`, `9810`, `9928`.
- Chosen before the wait: `conduit_cluster.py:983-996`, `conduit.py:9415-9425`; run admission_1 p_seal.
- Window left open by a dead thread: run admission_1 p_orphan. Wait at the Aether's end: run p_worldend.

**DevOps Information Strategies**

- `dev_ops/devops_information_strategy_builder.py:153-225` (no lock; replace by name);
  `dev_ops/information_strategies/*.py` (answers, ages, views); `devops_information_registry.py:342` (dropped).
- Count lost: the draft's first probe (8 threads, 3200 calls, 3193 counted). Views: run devops_2.

**Aetheric Mediator Plane**

- Claims per kind: `am/strategies/formation_load_transaction_strategy.py:125-140`,
  `frame_create_transaction_strategy.py:135-151`, `am/claim_mode.py:151-185`; run admission_2.
- Joins and thread checks: `am/mediator.py:462-533`, `744-810`; `am/transaction_session.py:655-702`; run admission_2.
- Wait: `am/mediator.py:125-127`, `1095-1133`. Release by identity: `am/claim_table.py:573-607`, `735-737`.
- Creations: `aether/aether.py:1492-1594` (identity, nesting, workers); Aether's end `aether.py:320-390`, `1435-1445`;
  run admission_2.
- Loads: `crystallizer/crystal_loader_system/crystal_loader_system.py:316-395`, `425-433`.
- Signed: #209, the five choices of 2026-12-19 (restored with the C17 fix), and the decision to keep the world
  creation identity (2026-12-19).
- No inverses, no leave-broken and no other kinds used outside the package (grep).

**Checked 2027-01-02.** The lines corrected or added that day rest on the evidence in
`coverage/check_change_control.md`.
