# Change control: draft for the whole design (#663)

**Signed off:** Not yet. Lines marked with a decision or a ticket are signed already.

## For src_architecture_design.md

### Main parts

- **DevOps Control Plane** owns, for one world, what is valid, what owes a check, what is broken and what was changed,
  the mirror of what is live and linked, and the creation gates that hold melds back. It tells a meld what has to be
  checked first, and an agent what needs repair.
- **Transaction Admission Plane** owns the open changes of one world and their claims. A claim is a change's hold on a
  thing that it needs. Changes that need different things run side by side, and the others take turns.
- **DevOps Information Strategies** owns a set of read-only questions about the mirror, such as what a transfer would
  reach, and how often each was asked. Nothing in Melder asks them today.
- **Aetheric Mediator Plane** owns the claims above the worlds. It keeps the creation of a world and a load apart.

### Who may use what

- **DevOps Control Plane.** AethericFrame owns it. Spellbook, Binding Pipeline, SpellCompiler, Conduit, ConduitWard,
  Meld and the rooms of Nexus use it. The one thing it writes into a Book is the flag "a check is owed".
  (*recovered*, read)
  - Only Melder opens and closes incidents (D25).
  - An agent reaches incidents and owed checks through its room, and a Conduit has no public call for them (D27).
- **Transaction Admission Plane.** Spellbook, Conduit and ConduitCluster Auto-Sharing use it. The Crystallizer and
  Nexus reach it only through the public calls of a Book or a conduit, and a user may open a change with
  `transaction(...)` on either. It uses the DevOps Control Plane's mirror and gates, and the Aether's load gate.
  (*recovered*, read)
  - `cleanup_spell` doesn't go through it (D2, D23). No meld does (*recovered*, read).
  - It claims no spell ids (D7).
- **DevOps Information Strategies** reads the mirror, and nothing else. No part and no public call uses it
  (*recovered*, read).
- **Aetheric Mediator Plane.** The Aether uses it for a new world, and the Crystallizer for a load. It uses no other
  part, and doesn't depend on the Aether (D24).

### What holds everywhere

- The admission plane keeps changes apart, and no new lock does (D23).
- Melder remembers who changed what, and why, in each world (D26). Not all of that is built yet.
- Melder doesn't manage agents. When the changes of two agents collide, that is theirs to settle, and Melder says what
  was left broken (D2).
- Above the worlds, a claim belongs to an identity: one actor on one thread (D22). Inside a world, a claim belongs to
  the change that took it, and ends with it (*recovered*, read).

### Open questions: Change control

1. **Should a thread ever wait for itself?** Inside `with book.transaction("bind"):`, a `root.link(other)` or a
   `root.notch_spell(...)` waits the whole limit, 30 seconds by default, and then raises, naming the thread's own open
   change. Above the worlds, a call inside its own open change never waits (D22). *Proposed:* refused at once, and the
   error names the open window.
2. **May a joined call go without claims?** Inside a link window between the conduits A and B, `A.link(C)` runs with no
   claim on C, and another thread can change C beside it. *Proposed:* no (D23). The joined call claims what it touches,
   and is refused at once when somebody else holds it.
3. **Does D34 cover incidents that no check can close?** D34 says that the flag is off only with no open incident.
   An incident that owes a repair after a failed transfer stays open with the flag down (#475), and one that points
   to a cause can, too. *Proposed:* the flag follows what owes a check, and D34 says so.
4. **What does the outcome of a change record promise?** A bind window whose own code raises is recorded "aborted",
   although what it bound stays bound (D13). *Proposed:* "aborted" and "failed" say that the change didn't end well,
   and never that nothing changed.
5. **Who is "who" in a change record (D26)?** A record names the Book or the conduit that made the change, and not the
   agent. Two agents working through one root leave records that look the same. *Proposed:* enough for now, and the
   agent's name comes with #641.
6. **Who are the information checks for?** Five are built, and nothing calls them. *Proposed:* they stay internal
   until the change management epic (#371) is taken up, and the design promises only that they change nothing.

## For src_components_design.md

### Component: DevOps Control Plane

- **Signed off:** Not yet. Lines with a D-number are signed already.
- **Job:** keeps, for one world: the verdicts on each spell, the mark and the flag that make a meld check, the
  incidents, the change records, the mirror of what is live and linked, and the creation gates. It repairs nothing,
  and doesn't manage agents (D2).
- **Promises:**
  - A change marks the spell, and the next meld reads the mark. There is no list of work to do (D35).
  - A Book has one flag for "a check is owed" (D34). It's also up during a late bind's window (*recovered*, read).
  - In a dynamic world, every broken spell has an incident, and the root cause has one that the others point to.
    Melder opens and closes them. An automatic world has none (D25).
  - A failed late bind or notch stands, and has its incident (D13, D14, D25). So does what a failed transfer couldn't
    take back (D16). Each class that takes what a cleanup removed owes a check, and is listed (D20).
  - The last 256 changes of each world, and its latest 256 closed incidents, are kept in memory (D26). An open incident
    is never dropped (*recovered*, read).
  - Agents reach it through their room: a capability or a codegen room, for the conduits that its Rift gives (D27).
    `devops_list_incidents` reads, and `devops_validate_pending` runs the owed checks. An agent can't open, close or
    label an incident by hand (*recovered*, read).
  - A change record holds the kind, the Book or conduit that made it, the conduits, the spell or index where the change
    names one, a notch's reason, the outcome and the time (*recovered*, run).
  - A change that ran leaves one record, also when it failed. A check and a refused request leave none
    (*recovered*, run).
- **What people see:** with nothing wrong, no open incident and the flag down. In a dynamic world, a meld that finds
  a class broken raises, and names the incident and its Book. When an incident can't be recorded, the call's own error
  is still raised, with a note, or the failure is logged (*recovered*, read). What is still owed stays listed.
- **Always holds:**
  - Only this part writes a Book's flag, from the open reasons, in one step with the change to them
    (*recovered*, read).
  - Incidents and change records decide nothing, and no meld reads them (*recovered*, read).
  - Nothing marks a conduit's "dirty roots" today, so that branch of the meld's check never fires
    (*recovered*, read; #297).
- **Threads** (D62, D63): one of each for a world, for every thread. Each store guards its own data. A reader of
  incidents or records gets frozen copies (*recovered*, read).
- **Cleanup** (D57, D64): it holds the verdicts, the incidents, the records, the gates and the mirror. The world ends
  it, after its conduits and clusters: first the verdicts, then the incidents, the admission plane with the records,
  the flag keeper and the gates, and the mirror last. A removed index takes its verdicts and gate along, and its
  incidents close. Afterwards every call raises, and records and incidents are gone (*recovered*, read).
- **Used by, and uses:** used by AethericFrame, which owns it, Spellbook, Binding Pipeline, SpellCompiler, Conduit,
  ConduitWard, Meld and Nexus rooms. Uses the Transaction Admission Plane, which it owns, and reads Spellbook,
  Binding Pipeline and SpellCompiler. Into a Book it writes only the flag.
- **How we'll know:** one mark and one next-meld check per change; flag up and down around each reason; one incident
  per cause, with pointers, none in an automatic world; the failed bind, notch, transfer and cleanup each listed; 256
  kept; rooms list only their conduits; one record per change, none for a check; nothing left after the world ends.
- **Known differences:**
  - D26 isn't built in full. Only a notch records why, a bind doesn't name its spell, and no public call or room
    command reads the records. Creating or deleting a cluster, a new link policy and the end of a root leave none.
    (#371)
  - D34: an incident can be open while the flag is down (#475; open question 3).
- **Made with:** the methods of the whole system (D59, D61, D63). A verdict and marks for each index, a flag for each
  Book, bounded lists in memory, frozen records.
- **Details:** none.
- **Why:** `decisions/INDEX.md`, D2, D13, D14, D16, D20, D25, D26, D27, D34 and D35; #372, #380, #386, #387, #529.

### Component: Transaction Admission Plane (Scope Acquisition)

- **Signed off:** Not yet. Lines with a D-number are signed already.
- **Job:** orders the changes inside one world: conjure, bind, link and unlink, borrow and give back, cluster changes,
  transfer, notch, index moves, and checks of a Book. It undoes no change itself, and it doesn't keep two agents apart
  at a cleanup (D2).
- **Promises:**
  - Every request ends in one of three ways: it gets in, it waits, or it's refused with who holds the place (D23).
  - The wait has a limit, 30 seconds unless the world sets another. The error names what was blocked and the ids of the
    changes that hold it (*recovered*, run).
  - A change gets all of its claims or none, and a start that fails gives them back (*recovered*, read).
  - A claim is exclusive, shared, or "adding to", which many may hold at once. Conjure, notch, an index move, a
    transfer and a check need their Book to themselves (*recovered*, read).
  - A check of a Book and a change of it never run side by side. While a late bind compiles, binds go on, and only a
    check waits (*recovered*, read; #531).
  - While a load runs, new changes on other threads wait, and are refused past the limit (*recovered*, read).
  - An open window belongs to its thread. A change of the same kind by the same Book or conduit on that thread joins
    it (*recovered*, read).
  - A window that ends in an error is recorded as not ended well. What it had changed stays (*recovered*, run with a
    bind window).
  - What a change closes at its start, such as a gate, is opened again on every way out (*recovered*, read).
- **What people see:** while waiting, the call blocks. A refusal is a `RuntimeError`, and nothing has changed. A world
  that forbids a kind of change refuses it at once. A window that is never ended keeps its claims, and every change
  that needs them runs into the limit (*recovered*, read).
- **Always holds:**
  - An exclusive claim is never held by two changes (*recovered*, read).
  - Nobody waits for a claim while holding a lock of this part (*recovered*, read).
  - No meld takes a claim. Slower binds are fine, so that melds stay fast (D18, D23).
  - A notch closes the gates, waits up to 30 seconds for the melds inside, changes, and opens them (D18).
- **Threads** (D62, D63): one for a world, for every thread. Each thread has its own open windows, and only it ends
  them (*recovered*, read).
- **Cleanup** (D57, D64): it holds the open changes and their claims, and borrows the mirror, the load gate and the
  record list. A change releases its claims when it ends, well or not. The DevOps Control Plane ends this part: open
  changes are dropped, neither finished nor undone, and then the claims, which wakes whoever waits
  (*recovered*, read).
- **Used by, and uses:** used by Spellbook, Conduit and ConduitCluster Auto-Sharing, and through the public calls of
  a Book or a conduit by the Crystallizer, Nexus and users. Uses the DevOps Control Plane's mirror and gates, and the
  load gate. `cleanup_spell` and melds stay outside (D2, D18).
- **How we'll know:** in, wait or refusal naming the holder; all claims or none, also after a failed start; two
  unrelated changes at once; a check against a bind and a notch; the load holding others back; one end by the owning
  thread; gates open after a failed notch; claims gone after every end.
- **Known differences:**
  - D23: a call that joins its own window of the same kind claims nothing more (run; no ticket; open question 2).
  - D17: a notch holds new melds of other spells on the roots that it seals, as long as it runs (run; #439).
  - D62: an index move or a transfer doesn't pause running melds (#410).
  - D62: a thread that waits for a change while the Aether is cleaned up gets an `AttributeError` about an internal
    field, and not a clear error (run; no ticket).
- **Made with:** the methods of the whole system (D59, D61, D63). One claim table for a world, all or nothing, with
  waiting outside it, and one small class for each kind of change that says what it needs.
- **Details:** none.
- **Why:** `decisions/INDEX.md`, D2, D7, D13, D14, D18 and D23; #361, #372, #483, #531, #564.

### Component: DevOps Information Strategies

- **Signed off:** Not yet.
- **Job:** answers questions about one world from the mirror, when a caller asks: which changes are open, which
  conduits a cluster reaches, what a transfer of a conduit would reach, a summary of the world, and whether the mirror
  agrees with itself. It changes nothing.
- **Promises:**
  - An answer holds ids, names and numbers, and no live object, so it may be kept (*recovered*, read).
  - The cluster and summary answers also say how old the facts under them are (*recovered*, read).
  - Asking for a check that doesn't exist raises `NotImplementedError`, and counts nothing (*recovered*, read).
  - Nothing runs a check by itself. Who wants one pays for it (*recovered*, read).
- **What people see:** nothing. No public call and no room command reaches them (*recovered*, read).
- **Always holds:** a check only reads the mirror (*recovered*, read).
- **Threads** (D62, D63): one catalog for a world. The checks keep nothing between two calls (*recovered*, read).
- **Cleanup** (D57, D64): it holds the checks and their counts, and borrows the mirror. It has no cleanup of its own:
  the mirror drops it when the world ends (*recovered*, read).
- **Used by, and uses:** used by nobody in Melder. Uses the mirror of the DevOps Control Plane, by its reading calls.
- **How we'll know:** each check on a known world; ids only; age shown; the unknown name; nothing changed by a run;
  counts right with several threads.
- **Known differences:**
  - D62: when several threads run the same check at once, its count can come out too low (run; no ticket).
  - D64: it has no cleanup, and what it holds is left to Python (read; no ticket).
- **Made with:** the methods of the whole system (D59, D61, D63). A list of checks by name, each a class without state.
- **Details:** none.
- **Why:** not on record. #433 looks at these objects.

### Component: Aetheric Mediator Plane

- **Signed off:** Not yet. Lines with a D-number are signed already.
- **Job:** orders what happens above the worlds. Today that is creating a world, loading a checkpoint and loading a
  formation (*recovered*, read). It stands above the planes of the worlds, and doesn't replace them (D24).
- **Promises:**
  - A claim belongs to an identity, one actor on one thread. A call inside its own open change joins it. A call of
    another identity gets in only when it names that change (D22).
  - A joined call never waits: it gets its claims at once, or is refused. It's also refused when it needs a stronger
    claim on something that the change already holds (*recovered*, read).
  - A load keeps its claim as long as it runs (D37).
  - Finding a world that exists never waits. Creating one on another thread waits for a load, 30 seconds at most, and
    is then refused (D37).
  - A checkpoint load, and a formation load that names no world, hold every world. A formation load into one named
    world, and the creation of a world, hold that name only. Loads still run one at a time (*recovered*, read).
  - Every way a change ends releases its claims (*recovered*, read).
- **What people see:** while a load runs, creating a world blocks. A refusal is a `RuntimeError` that names what is
  held and by whom, and nothing was built. When the Aether is cleaned up, whoever waits gets an error (*recovered*,
  run).
- **Always holds:**
  - A request gets all of its claims or none (*recovered*, read).
  - It depends on no other part, and not on the Aether (D24).
- **Threads** (D62, D63): one for the process. Each thread has its own open changes, and an open change is used only
  by its thread (*recovered*, read).
- **Cleanup** (D57, D64): it holds the claims, the open changes and a few facts about them. An identity belongs to its
  caller, who ends it. The Aether ends this part early, before the worlds, so that whoever waits wakes up. Inside, what
  borrows goes first, then the open changes, and the claims last. A world created after that takes no claim
  (*recovered*, read).
- **Used by, and uses:** used by the Aether and the Crystallizer. Uses only Melder's shared helpers (D24).
- **How we'll know:** join by the same identity, refusal across threads; a nested call that never waits; the load's
  claim from start to end; a birth that waits, then is refused; finding a world that never waits; no import of the
  Aether; waiters woken at the end.
- **Known differences:**
  - D22: every new world is claimed under the Aether's one identity, whatever the thread. Two at once share their
    claims, and the first to end releases both. Kept as it is by the owner on 2026-12-19 (signed, #209).
- **Made with:** the methods of the whole system (D59, D61, D63). A claim table of its own, with the same three kinds
  of claim as in a world, and one class for each kind of work. It can also undo a failed change or leave it in place;
  nothing uses either today (*recovered*, read).
- **Details:** none.
- **Why:** `decisions/INDEX.md`, D22, D24 and D37; the owner's direction of 2026-07-31 for a light plane that the
  Aether hosts; #209 and #382.

## Evidence

Paths are under `src/melder/`. "dev_ops" is `aether/aetheric_frame/dev_ops`, "ccm" is its `change_control_manager`,
"tm" is `ccm/transaction_manager/transaction_mediator.py`. Runs were small probes on branch head d9e5b1b03.

**Architecture lines**

- Who imports whom: grep of imports at head. The only flag write is `dev_ops/risk_manager/risk_manager.py:1263`.
- `cleanup_spell` takes no transaction and writes its own record: `aether/conduit/conduit.py:7344`.
- The Aetheric Mediator imports only its own package and `melder.utilities`: grep.

**DevOps Control Plane**

- Flag and reasons, window reason: `risk_manager.py:1214-1263`.
- Open incidents never dropped, 256 resolved: `incident_manager.py:135`, `:1250-1268`.
- Room reads and checks: `nexus/rift/command_system/command_system.py:1298-1428`. No caller of `acknowledge`,
  `suppress` or `list_change_records` anywhere (grep).
- Record fields: `tm:1268-1317`. Run: a late bind's record has no spell id and no reason; a notch refused inside a
  window wrote none; a window that raised wrote "aborted" and its late bind still melds.
- Checks write none: `tm:1264`; `tests/integration/.../test_aether_integration_change_records.py` (not run by me).
- Best-effort recording: `aether/conduit/meld/meld.py:2632-2647`, `aether/spellbook/spellbook.py:7440-7470`.
- Dirty roots: no caller of `notify_spell_changed` in the runtime (grep), #297.
- Cleanup order: `aether/aetheric_frame/aetheric_frame.py:369-438`, `dev_ops/dev_ops_manager.py:224-229`.
- Flag down with an open incident: `incident_manager.py:1201-1205`; #475 plan on #497.

**Transaction Admission Plane**

- Wait, error text, no lock held: `tm:1440-1510`. Run: "Timed out waiting for blocked scopes" with holder ids.
- All or nothing and give back: `tm:546-555`, embargo `try_acquire`. Modes: `embargo_manager.py:332-345`.
- Claims per kind: the strategy classes in `ccm/transaction_manager/strategies/`.
- Check: `validate_transaction_strategy.py`; `spellbook.py:11130-11183`. Load gate: `tm:525-528`.
- Same-kind join claims nothing: `tm:1645-1690`. Run: window for link A-B, `A.link(C)` inside; another thread's
  `D.link(C)` succeeded at once, while `D.link(B)` was refused.
- Self wait, run: `link` and `notch_spell` inside the thread's own bind window timed out; `bind_inactive`,
  `cleanup_spell`, a bind and `validate_resolution()` did not.
- Notch and other melds, run: a notch held open 1.5 s made a root's meld of an unrelated spell wait 1.5 s; a lesser
  conduit's meld did not wait (not looked into). `ccm/.../notch_transaction_strategy.py:315`.
- World end, run once: `Aether().cleanup()` with a thread waiting in `link` gave `AttributeError ... '_lock'`.
  Order: `ccm/change_control_manager.py:332-345`.

**DevOps Information Strategies**

- `dev_ops/devops_information_strategy_builder.py:153-225`: no lock. Run: 8 threads, 3200 calls, 3193 counted.
- No caller outside the registry that builds it (grep). The registry drops it: `devops_information_registry.py:342`.

**Aetheric Mediator Plane**

- Nesting and refusal: `aether/aetheric_mediator/mediator.py:462-533`, `nested_transaction_joiner.py`.
- Loads: `crystallizer/crystal_loader_system/crystal_loader_system.py:316-395`, `:425-433` (the loader's lock first).
- Birth identity: `aether/aether.py:1533-1590`. Aether's cleanup order: `aether.py:336-346`.
- World end, run: a world creation waiting behind a load's claim got `RuntimeError: ClaimTable has already been
  cleaned.` when the Aether was cleaned up.
- No inverses and no leave-broken outside the package (grep); only three kinds are submitted (grep).
