# Nexus, room commands, codegen and the viewer: draft for the whole design (#663)

**Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
already; lines marked *recovered* are not.

Read at source 0.2.8431 and checked at 0.2.8436. This file holds three Nexus components: a room's command surface,
its code engine and its viewer. The Rift, the room itself and the access rules are the other Nexus part.

## For src_architecture_design.md

### Main parts

- **RiftSpace Workstation And Command Surface** owns a room's commands, its workstation (where the room's agents
  keep things by name), and what the room tells listeners. It is how a caller acts in a room.
- **Codegen Internal Engine** owns the checking and running of the code that a codegen room hands it, and the source
  of what has run there. A codegen room runs code through it; a publish runs its module outside it.
- **Rift-Backed Frame Viewer Surface** is how a caller reads a room: what is in its linked worlds, one world or all.
  The context docs hold it as a part of AR Runtime Surface. Its calls bind and build nothing (*recovered*, read).

### Who may use what

- Agents, tools and the program act in a room through its commands and its workstation, and read it through its
  viewer. So does room code (*recovered*, read).
- The command surface may use the room's Rift, the worlds that the room is linked to, the Aether, the worlds that
  Nexus made, DevOps Control Plane, MutationResearch, the Crystallizer and, in a codegen room, the engine
  (*recovered*, read).
- A codegen room's commands and the code that runs in it use the engine (*recovered*, read).
- The viewer may use the Rift, what Nexus publishes, the room's compiled rules, MutationResearch and, in a static room,
  a conduit's live check (*recovered*, read).
- Forbidden: code in a static or a capability room (D52), and DevOps from a static room (D27).
- The engine decides no access rule, but for a world with none, and writes no memory record (*recovered*, read).

### What holds everywhere

- A room is a container of policies and features, and the user decides how tools work with it (D51).
- The kind of room says how much an agent may change (D52).
- Agents reach DevOps through their room (D27).
- A room is no sandbox. Its rules are checks inside the program's own process, and don't protect against code that
  means harm (*recovered*, read; the guide says it).
- A room runs a target's code, and a script, without holding its command lock or its workstation's lock (signed,
  #274). Where agent code still runs under a lock is open on #323.
- A room's end undoes nothing that was done through it inside a world: what it made, linked or built stays as long
  as that world does. A world that Nexus made may end with its last room, and takes all of it along (*recovered*,
  run).
- A room and its commands start no thread of their own. Code in a codegen room may start threads, and nobody waits
  for those (*recovered*, run).

### Open questions: nexus_rooms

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

## For src_components_design.md

### Component: RiftSpace Workstation And Command Surface

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** What a caller can do in a room: the commands of its kind, the workstation where its agents keep things by
  name, events and records. It decides which commands each kind offers, which rule each asks and what research a room
  sees. It doesn't decide what rules say or which code passes, and keeps a result only when asked (*recovered*, read).
- **Promises:**
  - A static room uses the objects that exist already, and creates none; it can still change what is inside them. A
    capability room has what a static one has, and more; it runs no code. A codegen room is the most open one, and
    runs code (D52).
  - The codegen and the capability room have the `devops_` commands, and the static room doesn't. They serve only the
    conduits that the agent's Rift gives it (D27).
  - Every room lists, explains and runs its own commands by name: `describe_commands()`, `describe_command(name)` and
    `run_command(name, arguments)`, which runs only a listed command: a name off the list, or arguments that don't fit
    its signature, get a refusal that says what was wrong. `tool_definitions()` describes each listed command from its
    help (signed, #339).
  - A room is live, static rooms too: what is in a linked world shows in the room and can be used there, under its
    rules, with no refresh by anybody. What has gone leaves the room, and no call fails because it went (signed, #428;
    built in Melder 0.2.8396).
  - Agents in one room share its workstation, with its names and its one target. One can change what another has
    selected. Whether a target's own methods are safe from several threads is the target's business (signed, #274).
  - The workstation keeps and uses what was put there. Finding things in a world is the commands' work (signed, task
    add_workstation_to_rift_space, 2026-04-11). A static room holds weakly unless told otherwise, and the others
    strongly. A weak hold that can't be made raises (*recovered*, run).
  - Agents add code as modules that Melder builds, through a codegen room. Melder takes none of the user's own modules
    into its care, and replaces none (D42).
  - A module is checked before it's published (*recovered*, read). Its name is refused when it's loaded already, is
    Melder's, the standard library's or an installed package's, or lies outside what the rules allow. It gets the
    room's builtins (signed, 2026-10-25, epic codegen_room_policy_defects). When its code raises, nothing of it stays
    loaded (*recovered*, run).
- **What people see:**
  - A command that a rule refuses raises `ValueError`. The conduit lists and counts leave a closed conduit out
    (*recovered*, read).
  - A call on a room that is going or gone raises `RuntimeError`; while its gate is only closed, `tool_definitions()`,
    a refusal of `run_command` and adding a listener still answer. A `devops_` command in a static room raises
    `RuntimeError` too (*recovered*, run).
  - A removal waits for a running command (signed, #274). What a command did before it failed stays done
    (*recovered*, read).
  - In a static room, keeping a result that can't be held weakly, such as a text or `None`, raises after the method
    has run. A listener that raises also gives the caller its error after the work is done; as a check or a run
    starts it stops the request instead, and on `binding_collected` its error is dropped (*recovered*, run).
- **Always holds:** The help, `run_command` and the tool list cover the room's own list, and nothing else (signed,
  #339). The workstation's lock is never held while a target's code runs (signed, #274). A room's end ends no value
  that was only put on its workstation (*recovered*, run).
- **Used by, and uses:** Used by agents, tools, the program and room code (`command`, `workstation`). Uses the Rift,
  Aether, Conduit, Spellbook, DevOps Control Plane, MutationResearch, Crystallizer, engine (*recovered*, read).
- **Threads** (D62, D63): one command system and one workstation per room, for all its agents, each with its lock.
  Each command holds a gate ticket. All take turns on the command lock but the target and help commands, the checks of
  `devops_validate_pending` and a running script (*recovered*, read). That a target's code and a script don't run
  under the lock is signed (#274). `meld`, and a module's code while it's published, do (#323). A check or a publish
  that waits for a running script holds the lock, so the others wait behind it (*recovered*, run). Open on #344, #593.
- **Cleanup, one of its responsibilities** (D57, D64). The two rows are signed (#419):

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | A room's workstation: what agents have put there by name | The room | One for all its agents | With the room. It clears what it holds, and what it only points to weakly never kept anything alive |
  | A room's commands, memory, events, viewer and code runner | The room | One for all its agents | With the room |

  A second cleanup does nothing, and a later call raises. A published module stays loaded (*recovered*, run). Open on
  #344. The order is in Details.
- **How we'll know:** each kind's list is its own set, and the static one creates no conduit and runs no code. A name
  off the list runs nothing. A late bind needs no refresh. A selected target holds for its call. A removal waits. A
  refused or failed publish leaves nothing. Nothing the room held outlives it.
- **Known differences:**
  - Not every rule holds in every command yet (#419, #425, #428, #590), and hooks misfire with two agents (#285).
  - D52: the static room isn't fully kept (#428; F29, F36, F41). Its three `describe_spell_status_` commands are in no
    other room, although a capability room is to have what a static one has (N21).
  - D42: publishing replaces names of the program's own (F20), and a failed publish can remove another's parent (F21).
    After a save and a load, a published module gets all of Python's built-ins, not the room's (F5; D103).
  - A handed-out conduit or spell still works after the room ends, against the signed cleanup line (#312, #419).
  - "No call fails because it went": listings raise for an item that ends meanwhile (N22), and a returned scope still
    counts for `has_conduit_id` (N28). A link beside a command can make it raise "already been cleaned" (N2).
  - Room code reaches the engine past the command gate, hooks and records (F19), and can stop later rule changes (F23)
    or end the viewer (F39). A research write can change lanes that hold another world's work (F35).
  - `Nexus.cleanup` waits past its time limit for a command that holds the lock, against #274 (N6).
  - D57 and D64: event and memory records aren't ended, and an ended Aether stays held (N20, N33). It reads private
    data of the Aether, the worlds, conduits and the Rift (D59; no ticket).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** "Details: RiftSpace Workstation And Command Surface" below; every command of every room, in
  `canvases/nexus_commands.md`.
- **Why:** `decisions/INDEX.md`, D27, D42 and D52; #274, #339, #428 and #615; the canvases of rooms and commands (#450).

### Component: Codegen Internal Engine

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** Decides whether source may run under a world's codegen rules, what it is given when it runs and what comes
  back, runs it, and gives a publish its check and builtins. It doesn't publish (the room's command does). It must not
  decide a world's rules, but for a world with none, or write a memory record, and ends nothing that it borrows. It is
  no sandbox (*recovered*, read).
- **Promises:**
  - A codegen profile limits the Python that a room may run. What it says about conduits and spells doesn't hold for
    room code yet (D31, #338).
  - Code that a room made keeps that room's limits when a saved world is loaded: what the room took away is taken away
    again (D103). *Not built yet.*
  - Room code gets `viewer`, `workstation`, `target`, `command` and `codegen`, under `safe` too (signed, #337).
    `target` is the workstation's target as the run starts, or `None` when there is none (*recovered*, run).
  - The source is checked before anything is built or run, and refused code doesn't run (*recovered*, read).
  - The engine takes a world's codegen rules as they were compiled, and adds a few refusals of its own in every world
    (below). A world that the room holds no rules for runs under the `safe` rules (*recovered*, run).
  - Under `safe`, `hybrid` and `precision`, `open` is refused. `import` and `__import__` answer to one import rule,
    before the run and during it (signed, 2026-10-25, epic codegen_room_policy_defects). The program's own rules can
    allow `open` again under `hybrid`, also with the `precision` layer; `safe` refuses that (*recovered*, run).
  - What the code puts in `result` comes back, and what it prints, up to 65,536 characters unless the room sets
    another limit or turns this off. The program's own output isn't redirected (signed, #337).
  - Every run has an id. A failure in room code says the line, the run that the line is from, and its text. The room
    keeps the source of every run that passed the check until the room is removed (signed, #339).
  - Each run starts with fresh names. What a later run needs goes on the workstation (*recovered*, read).
  - Not promised: a time limit on a run or a way to stop one (#345), that threads the code starts end with the run,
    or protection against code that means harm (*recovered*, read; the threads run).
- **What people see:**
  - A refusal is an answer: not accepted, and why. It names the first fault only, and the answer of
    `validate_codegen` has no run id (*recovered*, run).
  - A failed run is an answer too, and what the code did before stays done. Only an `Exception` comes back in the
    answer; other errors reach the caller (*recovered*, read).
  - Some source raises instead of answering. `return` outside a function passes the check, and the run raises
    `SyntaxError`. An expression nested very deep (`RecursionError` or `MemoryError`) or a lone surrogate
    (`UnicodeEncodeError`) raises in a check too. So does a run whose error can't be turned into text (*recovered*,
    run).
  - Every profile refuses `async def`, `await`, `async for` and `async with` statements, `global` and `nonlocal`; an
    async generator expression passes. `safe`, `hybrid` and the `precision` layer also refuse `super().__init__()`
    and `type(x)` (*recovered*, run).
  - A published module is checked as if it ran in the room, but has only the builtins: `workstation` in it raises
    `NameError`, and its `print` goes to the program's output (*recovered*, run; read for the print).
- **Always holds:** Check, then build the names, then compile and run. The commands write the memory record of a run,
  never the engine (*recovered*, read).
- **Used by, and uses:** Used by the codegen room's code commands and, through `codegen`, by room code. Uses the Rift's
  codegen rules, the room's settings for `print`, its viewer, workstation, commands and events, and the `safe`
  profile's denied names (*recovered*, read).
- **Threads** (D62, D63): one engine for each codegen room, one object for all its agents. One lock is held for a whole
  request (#323), and the room's events are sent under it. Each request has its own context, names, printed text and
  result (*recovered*, read). The room's command lock isn't held while a script runs (signed, #274).
- **Cleanup, one of its responsibilities** (D57, D64):
  - It holds its checkers, the builder of a run's names, a compiler, a runner, a monitor and the kept sources. It
    borrows the Rift and the room.
  - The room ends it before the rest of the room, and it waits for a running script. It ends the monitor, empties the
    kept sources and lets the rest go. A second cleanup does nothing, and a later call raises (*recovered*, read).
  - Nothing ends the objects of a request; they go with the last reference. A function kept on the workstation keeps
    its run's names alive until it's let go (*recovered*, read). Threads that room code started go on (*recovered*,
    run).
- **How we'll know:** refused code builds and runs nothing. Each denied builtin and import is refused, before and
  during a run. The answer's keys and `reason` values for a good, refused and failed run, and the quoted line. The
  print limit. Each source that raises instead of answering. Runs take turns. Nothing that the engine held stays alive
  once the room ends.
- **Known differences:**
  - D31: room code imports any module (F15), gets out of the room's built-ins (F16), reads dunder attributes through
    `match` (F17), imports and takes over input through `help` (F18), and reaches the engine past the command gate
    (F19). An allow of `__import__` with imports off opens every import (F22).
  - D31: a run is judged only by the code rules of the world that it names (F56).
  - A rule change doesn't reach a function kept from an earlier run, and the ban on nested runs covers `codegen` only,
    not `command` (F33). `exit()` under `safe` closes the program's standard input and raises into it (F34).
  - D103 isn't built: after a save and a load, a published module gets all of Python's built-ins (F5).
  - A script and a waiting check can stop each other for good (#593; N1). `Nexus.cleanup` waits for a running script
    past its time limit, although it's meant to log that and go on (#274; N6).
  - Its cleanup ends only the monitor: its other parts, the objects of a request and the object that gives room code
    its nested runs are only let go (D57, D64; N20).
  - It reads a world's rules through a private call of the Rift, and writes the rules for a world with none a second
    time (D59, D61; no ticket).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** "Details: Codegen Internal Engine" below; the checks one by one, in `canvases/nexus_room_code.md`.
- **Why:** `decisions/INDEX.md`, D31 and D103; #337 and #339; the owner's decisions of 2026-10-25; the canvas of room
  code (#452).

### Component: Rift-Backed Frame Viewer Surface

- **Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
  already.
- **Job:** The reading side of a room: `rift.space.frame_viewer`, `rift.get_frame_viewer()`, and `viewer` in room code.
  It reads what Nexus publishes about the linked worlds, and the room's rules, and gives links, summaries and
  descriptions, for one world or all. In a static room it also asks whether a spell has a live object. It doesn't
  decide what the rules say, and must not bind, build or change anything in a world (*recovered*, read).
- **Promises:**
  - One viewer for each room, for the room's whole life; it keeps no copy of a world (*recovered*, read).
  - A live room's lines in AR Runtime Surface hold for its reads (signed there, #428 and #594).
  - A call about one world names it with `frame_name`; there is no default world (*recovered*, run).
  - A spell is named by a source id, `book id:spell id`, and a room lists one version of each index, the active one
    (*recovered*, run). A listing's order is fixed: the world, conduits by id, spells by Book and spell id
    (*recovered*, read).
  - `list_spells`, `list_conduits` and the view helpers leave out, without a word, what the rules hide, and their
    descriptions give only the sections that the rules show. The viewer's name, id and record calls ask no rule.
    `describe_missing_surface` and `explain_target_access` say what is left out (*recovered*, run). Open on #421.
  - `count_spell_records` and `count_conduit_records` count what the room shows (signed, #594). The other calls over
    several worlds answer from what is published and ask no rule (*recovered*, run). Open on #421.
  - In its reads about one world, a static room's `list_spells` and view helpers show a spell only while the conduit
    that owns it holds a live object of it, never a `many`, one for each spellspace or a managed spell. Its record
    calls, descriptor topology and frame summary count or name the others (*recovered*, run). It asks whether an object
    exists and builds none (D52).
  - `get_view_frame`, `get_view_conduit`, `get_view_spell` and `get_view_multiframe` give a new helper each call. In a
    capability or codegen room a held one shows what came later. A static room's one-world helpers keep the spells
    that were live when they were made, so a caller that wants today's answer takes a new one (*recovered*, run).
  - The spell helper gives research and source of a shown spell in every kind of room. With research off it says so
    (*recovered*, run), and it never starts research (*recovered*, read).
  - Not promised: how long a read takes, one moment across calls or across the parts of one answer, or that every
    value is a plain copy (*recovered*, read).
- **What people see:**
  - A get or describe call gives the same "was not found" for a hidden thing and for one that isn't there. A wrong
    `frame_name`, and a world that the room isn't linked to, raise `ValueError`, each with its own text (*recovered*,
    run).
  - An ended room's reads raise `RuntimeError`, also through a held helper; while it's removed, new reads raise
    "RiftGate is closed." (*recovered*, run).
  - In a capability or codegen room a held one-world helper raises after a change of its world's rules, a refresh or
    a link of a world, and the caller takes a new one (*recovered*, run).
  - A read beside a link or a refresh can fail with an error that it can retry (signed, #274). Neither waits for the
    reads (*recovered*, read).
  - After a linked world ends, its listings raise `ValueError` about a missing frame description, its summaries give
    zeros, and its name stays listed (*recovered*, run). Open on #312.
- **Always holds:** every public read of the viewer and the helpers it makes holds the caller's ticket at the room's
  gate; a read inside another passes by re-entry (*recovered*, read). It runs the room's viewer hooks, but two reads at
  once can skip them (*recovered*, run). A removal waits for the reads inside and refuses new ones (signed, #274).
- **Used by, and uses:** Used by agents, tools, the program and room code. Uses the Rift (its view of each world and
  its gate), the room's hooks, what Nexus publishes, the room's compiled rules, the compiler's profile records, in a
  static room a conduit's live check, and MutationResearch, found through the Aether (*recovered*, read).
- **Threads** (D62, D63): one object for all threads, shared by the room's agents. A read runs on the caller's thread
  and starts none. A removal or a change of rules waits for the reads inside, and a new read waits while the change is
  applied (default settings); a link or a refresh doesn't wait (*recovered*, read).
- **Cleanup** (D57, D64):
  - The room ends the viewer, which lets go of the Rift and the room's hooks. A helper that a caller asks for is the
    caller's to end, as is a `clone()`, whose calls raise once the room has ended. A second cleanup does nothing, and a
    later call raises (*recovered*, run).
  - Nobody ends the helpers and links that the viewer makes for one call, the one-world helper under a conduit or spell
    helper, or a static room's filtered copy of the rules (*recovered*, read; views canvas 4 and 8).
- **How we'll know:** each listing after a late bind and an end; every public read beside a thread that binds and
  ends, and beside a link; a static room before and after a meld; each section hidden, and every call read; research
  on and off; every call after the room ends.
- **Known differences:**
  - "No call fails because it went" (signed, #594): the calls that describe or filter every item, and a detailed
    spell's profile read, can raise for one that ends meanwhile (N22, N34).
  - A read beside a link or a refresh can raise `AttributeError`, not the error to retry of #274 (N23).
  - A returned scope stays listed (N28), and so does a world that ended (#312). A held static helper doesn't show what
    came later (#428), and it, or an old room on a world made again, keeps the old rules (F38).
  - The record calls and calls over several worlds ask no rule (#421); peer ids, policy and the ids of hidden spells of
    a shown spell's index come out (#419); rules that hide a whole world or a member hide nothing (#425).
  - A hidden spell is reached and built through a shown one (F37); the program's own classes (F41), live objects (F51)
    and an existing object's `repr` (F40) come out; a handed-out object can be cleaned and break a spell (F42).
  - Research reads name unlinked worlds (F43), hidden conduits are named (F44), the viewer's description of itself
    carries a path of Melder's (F45), and a source view reads whatever file a module named (F48). Room code can end
    the viewer (F39).
  - Hooks are skipped when reads overlap (#285). In a static room, one broken spell that takes a spell-space object
    makes every one-world read raise until it's cleaned up (N24).
  - It reads private data of the Aether (D59), and the helpers, links and copies above aren't ended (D57; no ticket).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** "Details: Rift-Backed Frame Viewer Surface" below; `canvases/nexus_views.md`.
- **Why:** `decisions/INDEX.md`, D51, D52, D57 and D64; #274, #421, #425, #428 and #594.

## Details: RiftSpace Workstation And Command Surface

- **Calls by name.** A refusal of `run_command` or of the help is `accepted: False` with `command`, `reason`,
  `message`, and the supported commands or the missing and unknown arguments; a call that works isn't wrapped. Each
  tool definition is the command's name, its help up to the arguments, and a JSON Schema of the arguments (signed,
  #339). `run_command` checks no values, and what a command raises reaches the caller. Arguments that aren't a mapping
  of names raise `TypeError`. `tool_definitions()` and a refusal of `run_command` take no ticket at the gate
  (*recovered*, run).
- **Codegen commands.** `validate_codegen`, `execute_codegen` and `materialize_codegen` may leave out `frame_name`:
  then it's the room's only linked world (signed, #339).
- **Spell lookups.** The `get_spell_by_` lookups answer by the room's kind. A static room hands out the object that
  exists already, and refuses a spell that keeps no single one (`many`, one for each spellspace, a managed quantity)
  or has none yet. A capability room hands out the spell itself. A spell id or a source id finds its version only while
  that version is the active one, and never answers with another; an index id finds the active version (*recovered*,
  run). The static room's three `describe_spell_status_` commands say whether a spell is published, open to commands,
  of a kind with one object and live, and give the first reason why it isn't available instead of raising
  (*recovered*, read).
- **Worlds.** `link_frame` links the room to another world, as every link does, and `get_nexus_frame` hands out the
  root of a world that Nexus made, going by the frame mode alone (F29). A link of `default` before that world exists is
  refused, and leaves an empty world of that name behind. Without a name, `get_nexus_frame` asks for a world by the
  frame mode, not the linked one. A conduit, spell or DevOps command that names a world the room isn't linked to raises
  `ValueError`; codegen calls can accept one (#311) (*recovered*, run).
- **Handed out.** A conduit, a spell, a conduit cloud or a state object is handed out as itself, not as a copy.
  Incident records are copies (*recovered*, read).
- **Ids.** A conduit id or a spell index id that was never published, and the index id of a removed spell, are refused
  as "disabled", like a closed one. `find_conduit_id_by_name` answers None for a conduit that is missing or closed. A
  lesser scope keeps its id with its place in the pool: once the scope ends, the commands that use it say "not found"
  (`has_conduit_id` still answers True), and when the place is handed out again, the old id names the new scope
  (*recovered*, run).
- **Making things.** What `meld` builds belongs to the scope that built it (D11), and the room ends none of it. Lesser
  conduits, links, clusters and memberships that a room makes stay until somebody ends them, or their world ends. A
  cluster command asks whether the conduit it's given is open, and then acts on the world's clusters: one made through
  one conduit can be deleted through another. A room's new cluster shares by index, and not everything (*recovered*,
  run).
- **The target.** `execute_target_method` keeps a result only when it's given `bind_as_name`, and after the method has
  run. The method can't be given a keyword argument named `method_name`, `bind_as_name`, `bind_as_store` or
  `bind_result_weak_ref`; through `run_command` and the tools it gets arguments by name only (*recovered*, read).
  `cleanup_target()` calls each of `cleanup`, `close` and `dispose` that the target has, and the name stays bound. In
  a static room a bound method held weakly is gone at once, and a bind that fails drops what the name held before
  (*recovered*, run).
- **DevOps.** `devops_list_incidents` gives copies of the incidents of one conduit's Book, of every status or of the
  one asked for; a lesser conduit's Book is its root's (*recovered*, run). `devops_validate_pending` runs the owed full
  checks of that Book one at a time, builds nothing, and lets the room's other commands run meanwhile. It returns the
  spell ids that passed; when a check fails, it checks the rest and then raises one `SpellbookValidationError`;
  another kind of error ends the batch at once (*recovered*, read).
- **Research.** Which versions research answers for stands under AR Runtime Surface (signed, #428 and #615). Of the
  research commands, only the codegen room has the ones that write, and a version that a write names has to be held by
  a linked world. A composition is in reach while one of its members is, and an answer about it shows those members
  only. `research_heads` names every open lane, with None where nothing in it is in reach, and the limit of
  `research_recent` counts only events that the room may see (*recovered*, read). While research isn't switched on,
  every research command raises `RuntimeError` saying so; a lane or a diff strategy that doesn't exist raises
  `KeyError`. `research_preview` runs and binds nothing and writes nothing to the research record; given a world's name
  it first runs that world's check of the code (*recovered*, run). A write on a lane names no version, and can change
  a lane that holds only another world's work (F35).
- **Publishing.** A publish answers `materialized: True` with the module's name, the hash of its source, its file
  name, its public names and the check's answer, or `materialized: False` with the name, the check's answer and, for a
  refused name, `refusal` (*recovered*, run). A name that isn't dotted Python names raises `ValueError`
  (*recovered*, read). The whole program can import the module by its name, and nothing in Melder takes it back
  (*recovered*, run).
- **Records.** While someone listens to the room's memory, a command that returns and can name one world leaves a
  record; a preview with a world also leaves the check's record. A code command also records a run that is refused or
  fails and still answers; one that raises leaves none. A publish's record says only whether the checks passed. A
  record holds the command's name, the world and the room's ids; a code command's also holds the whole source, its
  hash, the run id and whether it passed, never the result or the printed text (*recovered*, run).
- **Hooks and listeners.** Hooks run around each command, under `codegen` for the code commands and `command` for the
  rest. A pre-hook that raises stops the command, and a post-hook that raises takes the answer's place after the work
  is done. While two calls of one room overlap, hooks can be skipped (#285). A listener that raises stops the
  listeners after it, and the caller gets its error after the work is done; as a check or a run starts, it stops the
  request first; at a run's end it takes the place of the answer, and the work stays; on `binding_collected` its error
  is dropped (*recovered*, run).
- **No world name.** A command that works on a linked world, given no name, uses the room's only one; with none or
  two, it raises (*recovered*, read).
- **Cleanup order.** The code runner and the DevOps part end first, then the viewer, commands, workstation, events and
  memory. Each lets go of what it only borrows. The commands' cleanup waits for a command that holds their lock
  (*recovered*, read).
- **Not promised:** a time limit on a command, the order of a list of conduits, the wording of errors and of tool
  descriptions, and anything on a command object that isn't on the room's list (*recovered*, read).
- **Known differences, finer:** `research_diff` of two compositions raises `KeyError` in a capability room unless
  `strategy="members"` is given (canvas of commands, 18; no ticket). Several errors don't say what to do: "disabled"
  for an unknown id, "Rift has no default runtime frame." (pass `frame_name`) and "Projection set for frame ... was
  not found." (link the world) (*recovered*, run).

## Details: Codegen Internal Engine

- A name that neither the code, the five objects nor the allowed builtins provide is refused before the run. A name
  bound anywhere in the code counts everywhere in it (*recovered*, read).
- The checks go by the written name: a function of the code's own named `dir` or `type` is refused where the builtin
  is (*recovered*, run).
- A run's builtins are the interpreter's at that moment, the program's own additions included, less the names that the
  rules deny (*recovered*, run).
- `viewer`, `workstation` and `command` are the room's own live ones, and `codegen` is made for the run (*recovered*,
  run).
- `result` comes back as the object itself, not a copy, and a `result` of `None` adds no key. Only what the code
  prints with `print` and no `file=` is kept; other output goes to the program's, and the text of an error has no
  limit (*recovered*, run).
- A refused or failed run says which in `reason`: `codegen_execution_validation_failed` or
  `codegen_execution_runtime_failed`. A check says `codegen_validation_accepted` or `codegen_validation_failed`
  (*recovered*, run).
- A check sends two room events, and a run that answers four. They carry the run's id, the code's hash and length,
  whether it was accepted, and a failed run's error text, never the code (*recovered*, run).
- A class or function that room code defines says that it comes from `builtins` (#345) (*recovered*, run).
- Not promised: the file name that a run's errors and tracebacks show (*recovered*, read).

## Details: Rift-Backed Frame Viewer Surface

- The viewer and its four helper types are public names. A one-world helper borrows the published records, the room's
  rules and its hooks; a conduit or spell helper borrows a one-world helper, and the several-worlds helper borrows the
  viewer (*recovered*, read).
- A one-world helper is bound to its world; `frame_name` on its calls only checks (*recovered*, run).
- A listing takes the rules' answer once and leaves out what has ended since. An answer built from several listings
  can disagree with itself (*recovered*, read).
- A view writes nothing to disk; a source read may read a module's file (*recovered*, read).
- Not promised: cleaning a helper while another thread uses it (*recovered*, read).
- A listed spell shows its binding name, or its spell name without one (*recovered*, read).
- A `get_...` call raises when its field or section isn't shown or published. The reads of one detail section say why
  it's missing: not detailed, closed by the rules, or not published (*recovered*, run).
- A relationship between two spells shows only when both are shown and the source's binding section is
  (*recovered*, read).
- A value with a text `name` comes as that text: a function's parameters come as their names only, and a detailed
  class profile as the class's name. The profile reads give the whole profile (*recovered*, run).
- With research on, the source of a spell that was never recorded raises `KeyError` (*recovered*, run).
- A static room's frame summary counts spells that have no live object, and doesn't list them (*recovered*, run).
- A pooled scope that is used again without a name still reads as pooled (*recovered*, run).
- A read of one spell first builds every link of its world: about 0.3 ms with 12 spells and 11 ms with 802.
  Describing every spell grows with the square of the count, seconds at 800 (*recovered*, run, on a busy machine).
- A scope that went back to its pool stays listed while the pool keeps it: a named one as pooled, one without a name
  as a live lesser conduit (*recovered*, run).
- `list_nexus_frame_names` and `list_non_nexus_frame_names` also name worlds that the room may link and hasn't
  (*recovered*, run).
- Known differences, finer: `find_spell_by_binding_name` also matches the class name of a spell without a binding name
  (views canvas 21); why detail is missing is decided twice, with two answers (D61; no ticket); in a static room,
  `list_viewer_method_names_ast_json` and `describe_viewer_class_surface_ast_json` list three methods where another
  room's list about 150 (no ticket).
- The views canvas is signed (2026-12-31); what it says about a room that waits for a refresh is older than #594.

## Evidence

Paths are below `src/melder/nexus/rift/` unless they start with `src/`, `docs/` or `tests/`. "Probe" means a small
script against a real Nexus and real rooms: the first draft's own on 0.2.8431, and the readers' on 0.2.8433 and
0.2.8434, named by reader and number in the coverage files (session scratch, may be gone). "Check run" is a run of
the check in `coverage/check_nexus_rooms.md`, at 0.2.8438.

### Architecture lines

- Viewer for all callers: `frame_viewer/frame_viewer.py:142-221`, `rift_space/rift_space.py:270-275`,
  `codegen_system/namespace/strategies/codegen_room_objects_strategy.py`.
- What the command surface and the viewer use: `command_system/command_system.py:1262-1296, 2328-2373`,
  `command_system/codegen_command_system.py:913-915`, `frame_viewer/view_spell.py:706-719`.
- The engine's users: `command_system/codegen_command_system.py:661-670, 798-807`,
  `codegen_system/namespace/codegen_control_surface.py:87-170`.
- No sandbox: `docs/expert/agent-rooms.md:108`.
- A world with no rules, and no record: `codegen_system/codegen_system.py:503-553`.
- A room's end: `command_system/capability_command_system.py:432-620, 654-690`;
  `src/melder/nexus/nexus_frame_manager.py:657-683`; probes (room_commands_1: p3, p5, p22, p23).
- Threads: no thread or timer is started anywhere under `src/melder/nexus/` (searched); probe (room_commands_1: p11).

### RiftSpace Workstation And Command Surface

- Lists: `command_system/command_system.py:139-166`, `command_system/static_command_system.py:63-68, 771-791`,
  `command_system/codegen_command_system.py:85-150, 2335-2361`,
  `command_system/capability_command_system.py:1726-1749`. Probe: static 21, capability 69, codegen 62, 88 in all;
  only static lists the three status commands.
- Calls by name: `command_system/command_system.py:1455-1529, 1614-1651`, `command_system/command_catalog.py:262-433`;
  probe (room_commands_2: p1, p10).
- Spell lookups: `command_system/static_command_system.py:265-367, 369-547, 700-769`,
  `command_system/command_system.py:963-1141`; probes (room_commands_2: p6, p14).
- Worlds: `command_system/command_system.py:1262-1296`, `rift.py:832, 971-988, 1327-1356`,
  `src/melder/nexus/nexus_frame_manager.py:446-483, 740-791`; probes (room_commands_2: p4, p7, p8, p11, p15).
- Ids: `command_system/command_system.py:1956-2019`; `src/melder/aether/conduit/conduit.py:310, 705-745`; probes
  (room_commands_2: p6, p16, p17, p18).
- Workstation and target: `rift_space/workstation.py:189-235, 619-761, 795-844`, `rift_space/static_rift_space.py`;
  `command_system/command_system.py:1143-1260`; probes (a text bound in a static room raised `TypeError`, a failed
  bind dropped the old name, `cleanup` and `close` both ran, a bound object's `cleanup` wasn't called at the room's
  end); canvas of rooms, 20 to 24.
- Making things: `command_system/capability_command_system.py:482-652, 1065-1142`,
  `src/melder/aether/aetheric_frame/conduit_cloud.py:807-821`; probes (room_commands_1: p3, p5, p15).
- DevOps: `command_system/command_system.py:305-324, 1298-1428`,
  `rift_space/devops_system/rift_devops_system.py:174-335`; probes (room_commands_2: p6, p11).
- Research: `command_system/command_system.py:2328-2432, 2885-2900, 3264-3289`,
  `command_system/codegen_command_system.py:1830-1848`, `command_system/capability_command_system.py:1148-1170`;
  probes (room_commands_2: p4, p7, p12).
- Publishing: `command_system/codegen_command_system.py:900-1035, 1088-1167`; probe, the module had no `workstation`,
  and after its failure it wasn't in `sys.modules`.
- Refusals, default world, removal: `command_system/command_system.py:1246-1260, 1654-1747, 1934-2050, 2287-2308`,
  `command_system/capability_command_system.py:242-430`, `rift.py:1077-1089`,
  `tests/component/melder/aether/test_rift_component_gate_drains_before_teardown.py`.
- Handed out: `command_system/command_system.py:642-1141`, `command_system/codegen_command_system.py:221-604`.
- Diff default: `command_system/capability_command_system.py:1259-1288`,
  `command_system/codegen_command_system.py:1281-1316`; probe (room_commands_1: p4).
- Records, listeners, hooks: `command_system/command_system.py:1783-1821, 1877-1895`,
  `command_system/codegen_command_system.py:674-683, 812-821, 1023-1032, 2241-2277`,
  `rift_space/memory_system/rift_memory_system.py:177-181, 397-400`,
  `rift_space/event_system/rift_event_system.py:254-257`, `rift_space/rift_space.py:806-888`; probes (a failed command
  left no record, a failed run left one, the caller got a listener's error and the work was there); the canvas of
  rooms, 27, 29 and 30.
- Threads: `command_system/command_system.py:1419-1428, 1448-1453`,
  `command_system/codegen_command_system.py:661-670, 798-807, 927-988`,
  `command_system/capability_command_system.py:1066-1094`; probes (room_commands_1: p13; room_commands_2: p2).
- Cleanup: `rift_space/rift_space.py:304-342`, `rift_space/codegen_rift_space.py:181-188`,
  `rift_space/capability_rift_space.py:135-154`, `command_system/command_system.py:235-247`; probe (room_commands_2:
  p3).
- Check runs: a world on the denied list reached by `get_nexus_frame`; a refused link of `default`; calls on a closed
  gate; `has_conduit_id` of a returned scope.
- Known differences: the Aether kept on the class, `command_system/command_system.py:167, 208`; private reads,
  `command_system/command_system.py:1124-1128, 2321-2373` and `command_system/capability_command_system.py:170-171,
  1163`; records without cleanup, canvas of rooms, 26; `Nexus.cleanup`, `src/melder/nexus/nexus.py:319-405`.

### Codegen Internal Engine

- Order, lock, kept sources, listeners: `codegen_system/codegen_system.py:163-194, 278-369`.
- A world with no rules: `codegen_system/codegen_system.py:503-553, 588-620`; probe, `frame_name="nowhere"` was
  accepted.
- `open` allowed again: `src/melder/nexus/acl/frame_acl_compiler.py:734-765`,
  `src/melder/nexus/acl/validator/profiles/codegen/safe_strategy.py:38-119`; probes (access_rules_1: p4, p5).
- The run's names: `codegen_system/namespace/strategies/codegen_target_strategy.py:109-117`,
  `codegen_system/namespace/strategies/codegen_builtins_strategy.py:119-178`,
  `codegen_system/namespace/codegen_namespace_configuration.py:68-86, 237-249`,
  `codegen_system/namespace/strategies/codegen_control_strategy.py:110-122`,
  `codegen_system/namespace/codegen_namespace_builder.py:263-282`.
- Refusal answers: `codegen_system/validation/codegen_validator.py:169-232`,
  `codegen_system/validation/codegen_validation_result.py:301-310`; probe.
- Errors and what raises: `codegen_system/execution/codegen_executor.py:128-152`,
  `codegen_system/codegen_transaction_context.py:117`, `codegen_system/codegen_system.py:364-367`; probe, `return 1`
  raised `SyntaxError` and `raise SystemExit(3)` reached the caller; (room_commands_1: p1, p2).
- Refused shapes: `codegen_system/validation/strategies/codegen_ast_structure_strategy.py:107-138`,
  `codegen_system/validation/strategies/codegen_attribute_access_strategy.py:115-125`; probe for `async`,
  `super().__init__()` and `type(1)` under `safe`; (room_commands_1: p14); canvas of room code, 10.
- Names and written names: `codegen_system/validation/strategies/codegen_name_resolution_strategy.py:117-267`,
  `.../codegen_builtin_policy_strategy.py:115-129`, `.../codegen_reflection_policy_strategy.py:184-202`.
- Answers, output, events: `codegen_system/validation/codegen_validation_result.py:147-231`,
  `codegen_system/execution/codegen_execution_result.py:195-268, 400-437`,
  `codegen_system/namespace/codegen_output_capture.py:123-203`,
  `codegen_system/observability/codegen_event_publisher.py:116-248`; probes (room_commands_1: p1, p2, p16, p21).
- Published module: `codegen_system/namespace/codegen_namespace_builder.py:139-163`; probe.
- Threads and the lock: probe, a second `execute_codegen` waited for a running script; `list_conduit_ids` didn't.
- Cleanup and the private call: `codegen_system/codegen_system.py:176-194, 608-609`,
  `codegen_system/namespace/codegen_control_surface.py:56-85`; no `cleanup()` call on a run's context, names or results
  under `src/melder/nexus/rift/` (searched); probe, after the room's end its validator, reporter, builder, compiler and
  executor weren't cleaned. Threads of room code: probe (room_commands_1: p11).
- `Nexus.cleanup`: `src/melder/nexus/nexus.py:319-353`; probe, with a drain limit of 0.5 s it returned only when the
  script ended, after 3 s.
- Check runs: a function kept from before a rules change still imports; a nested run through `command`; after a save
  and a load a published module has every built-in.

### Rift-Backed Frame Viewer Surface

- Life, helpers, `frame_name`, gate, hooks: `frame_viewer/frame_viewer.py:142-221, 2180-2346, 2481-2502, 6671-6718`,
  `frame_viewer/view_action_hooks.py:11-56`.
- Source ids, order, wrong names: `frame_viewer/view_frame.py:2244-2308, 2561-2582`; one version of each index:
  `src/melder/aether/spellbook/spellbook.py:4966-4972`, probes (views_1: 20, 22).
- An ended room: `rift_gate/rift_gate.py:317-383`, `rift_space/rift_space.py:304-342`; probes (views_1: 1, 3, 8).
- A static room's counts: `frame_viewer/static_frame_viewer.py:216-259`, `frame_viewer/view_frame.py:290-302`,
  `src/melder/nexus/acl/frame_acl_compiled_access_surface.py:638-662`; probe (views_1: 1).
- Public names: `src/melder/__init__.py:137-141`. Source reads: `frame_viewer/view_spell.py:724-783`,
  `src/melder/mutation_research/mutation_research.py:2000-2072`.
- Listings, sections, explanations: `frame_viewer/view_frame.py:595-706, 1965-2081, 2200-2309`,
  `frame_viewer/view_spell.py:249-258, 2469-2545`; probes (views_2: 3, 4, 13).
- Counts, and rules over several worlds: `frame_viewer/view_multiframe.py:767-879, 1865-1905, 1986-2031, 2033-3143`;
  probes (views_1: 1, 9).
- Static room: `frame_viewer/static_frame_viewer.py:181-359`; probes (views_1: 1, 12, 14, 15, 16, 24, 25).
- Held helpers: `frame_viewer/view_frame.py:2200-2309`, `rift.py:940-969`; probes (views_2: 3, 11, 17).
- Research and source: `frame_viewer/view_spell.py:667-783`,
  `src/melder/mutation_research/mutation_research.py:1922-1998`; probes (views_2: 14, 21).
- World names: `frame_viewer/view_multiframe.py:588-668`, `src/melder/nexus/nexus.py:3245-3307`; probes (views_1: 1).
- A link or a refresh under a read: `rift.py:795-832, 855-969`, `frame_viewer/frame_viewer.py:80-93`; probes
  (views_1: 3; views_2: 25).
- An ended world: `src/melder/nexus/nexus.py:3325-3348`; probe (views_1: 8).
- The pool: `src/melder/aether/conduit/conduit.py:714-772`; probes (views_1: 12, 13; views_2: 24).
- Items that go meanwhile: `frame_viewer/view_spell.py:166-195, 277-322`,
  `frame_viewer/view_conduit.py:160-188, 981-1161`, `frame_viewer/view_multiframe.py:2761-2854`; probes
  (views_1: 2, 3, 17, 23; views_2: 1, 12, 18, 22).
- Detailed profile: `src/melder/aether/spellbook/spellbook.py:948-971`, `frame_viewer/view_spell.py:2739-2828`; probe
  (views_1: 4).
- A broken spell in a static room: `frame_viewer/static_frame_viewer.py:319-326`,
  `src/melder/aether/conduit/meld/conduit_meld.py:964-996`; run by views_1.
- Cleanup: `frame_viewer/view_frame.py:134-158`, `frame_viewer/view_conduit.py:98-116`,
  `frame_viewer/view_spell.py:105-122`, `frame_viewer/view_multiframe.py:99-113`; no `cleanup()` call on a helper or a
  link under `src/melder/nexus/` (searched).
- Private reads: `frame_viewer/view_spell.py:706-719, 767-780`.
- Check runs: name and record calls list hidden spells; a static room's record reads with nothing live; hooks with two
  reads at once.
- Finer lines: values as names, `frame_viewer/view_frame.py:2406-2437`; why detail is missing,
  `frame_viewer/view_spell.py:423-451, 2776-2820`; the class describer,
  `src/melder/utilities/helpers/class_surface_ast_describer.py:250-295`; cost, `frame_viewer/view_frame.py:2186-2198`,
  probes (views_1: 7; views_2: 10).
