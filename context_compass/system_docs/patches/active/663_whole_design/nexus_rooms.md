# Nexus, room commands and codegen: draft for the whole design (#663)

**Signed off:** Not yet. Lines marked with a decision or a ticket are signed already.

Read at source 0.2.8431. This file holds two of the Nexus components. The Rift, the room itself and the access
rules are the other Nexus part.

## For src_architecture_design.md

### Main parts

- **RiftSpace Workstation And Command Surface** owns a room's commands, its workstation (where the room's agents
  keep things by name), and what the room tells listeners. It is how a caller acts in a room.
- **Codegen Internal Engine** owns the checking and running of agent code in one codegen room, and the source of
  what has run there. A codegen room runs code through it.

### Who may use what

- Agents, tools and the program act in a room through its commands and its workstation.
- The command surface may use the room's Rift, the worlds the room is linked to, the DevOps Control Plane,
  MutationResearch, the Crystallizer and, in a codegen room, the engine.
- Only a codegen room's commands, and the code that runs in it, use the engine.
- Forbidden: code in a static or a capability room (D52), and DevOps from a static room (D27). The engine decides no
  access rule and writes no record.

### What holds everywhere

- A room is a container of policies and features, and the user decides how tools work with it (D51).
- The kind of room says how much an agent may change (D52).
- Agents reach DevOps through their room (D27).
- A room is no sandbox. Its rules are checks inside the program's own process, and don't protect against code that
  means harm (*recovered*, read; the guide says it).
- A room runs a target's code, and a script, without holding its command lock or its workstation's lock (signed,
  #274). Where agent code still runs under a lock is open on #323.

### Open questions: nexus_rooms

1. Who ends a module that a room has published? An agent publishes `report_tools`, and the room is closed: the
   module stays loaded, and its name stays taken, until the process ends (#344, items 2 and 11). *Proposed:* it
   stays, like an object that is out in the program, and the design says that it's the program's from then on. A call
   that takes it back waits until somebody needs one.
2. Should a codegen room run one script at a time? Agent A's script waits ten minutes for something. Agent B in the
   same room can list conduits, and can't run or check code (#323, #345). *Proposed:* yes, as today. Whether a run
   can be stopped stays with #345.
3. A command's work is done, and something after it fails: the caller gets an error and no answer. In a static room,
   `execute_target_method("add", "tea", bind_as_name="x")` adds the tea, then raises `TypeError`, because the text
   that comes back can't be held weakly. An agent that tries again adds it twice. A listener that raises does the
   same. Is that wanted? *Proposed:* as for research (D78), it still raises, and the error says the work was done.
4. `safe` refuses `super().__init__()` and `type(x)`, and every profile refuses `global` and `nonlocal`. An agent
   writes an error class that calls its parent, and is refused. Is that wanted? *Proposed:* keep what guards against
   reflection, and say it in the profile docs. Letting `super().__init__()` through, and `nonlocal` under
   `full_access`, would each be a change with its own ticket.
5. Should code run that names a world the room isn't linked to? `execute_codegen("result = 1",
   frame_name="nowhere")` is accepted today, under the `safe` rules (#311). *Proposed:* refuse it, and name the
   linked worlds.
6. Should every successful command leave a record? In a room on two worlds, a command on the target or on research
   names no world, and a listener hears nothing of it. *Proposed:* yes, with no world where there is none.

## For src_components_design.md

### Component: RiftSpace Workstation And Command Surface

- **Signed off:** Not yet, but for the lines that name a decision or a ticket.
- **Job:** What a caller can do in a room: the commands of the room's kind, a workstation where the room's agents
  keep things by name, and events and records for listeners. It holds no access rules, and keeps no result of a
  command unless the caller names a place for it.
- **Promises:**
  - A static room uses the objects that exist already, and creates none; it can still change what is inside them. A
    capability room has what a static one has, and more; it runs no code. A codegen room is the most open one, and
    runs code (D52).
  - The codegen and the capability room have the `devops_` commands, and the static room doesn't. They serve only the
    conduits that the agent's Rift gives it (D27).
  - Every room lists, explains and runs its own commands by name: `describe_commands()`, `describe_command(name)` and
    `run_command(name, arguments)`, which runs only a listed command and answers a call it can't make with a refusal
    that says what was wrong. `tool_definitions()` describes each listed command from its help (signed, #339).
  - A room is live: a command works on what is in the linked worlds when it's called, and nobody refreshes anything
    (signed, #428; built in Melder 0.2.8396).
  - Agents in one room share its workstation, with its names and its one target. One can change what another has
    selected. Whether a target's own methods are safe from several threads is the target's business (signed, #274).
  - The workstation keeps and uses what was put there. Finding things in a world is the commands' work (signed, the
    owner, 2026-04-11). A static room holds weakly unless told otherwise, and the others strongly. A weak hold that
    can't be made raises (*recovered*, run).
- **What people see:**
  - A call that a rule closes raises `ValueError`. A call on a room that is going or gone raises `RuntimeError`, and
    so does a `devops_` command in a static room (*recovered*, read).
  - A command without a world's name uses the room's only linked world. With none or two, a command that needs one
    raises (*recovered*, read).
  - A removal waits for a running command (signed, #274). What a command did before it failed stays done
    (*recovered*, read).
  - In a static room, keeping a result that can't be held weakly, such as a text or `None`, raises after the method
    has run. A bind that fails also drops what the name held before (*recovered*, run).
  - `cleanup_target()` calls each of `cleanup`, `close` and `dispose` that the target has, and the name stays bound
    (*recovered*, run).
  - While someone listens to the room's memory, each successful command that can name one world leaves one record. A
    code command also records a refused or failed run, with the whole source (*recovered*, run).
  - A listener that raises stops the listeners after it, and the caller gets its error after the work is done
    (*recovered*, run).
- **Always holds:** The help, `run_command` and the tool list cover the room's own list, and nothing else (signed,
  #339). The workstation's lock is never held while a target's code runs (signed, #274). The room never ends a value
  that was only put on its workstation (*recovered*, run).
- **Used by, and uses:** Used by agents, tools and the program, through a room, and by room code as `command` and
  `workstation`. Uses the Rift (rules and gate), Aether, Conduit, Spellbook, DevOps Control Plane, MutationResearch
  (capability and codegen rooms), Crystallizer, and Codegen Internal Engine (codegen rooms).
- **Threads** (D62, D63): one command system and one workstation for each room, for all its agents. Every call holds
  a ticket at the Rift's gate. Most commands take turns on the room's command lock; the target commands and a running
  script don't (signed, #274). The workstation's lock guards its names. `meld`, and the code of a module that is
  being published, still run under the command lock (#323, open).
- **Cleanup, one of its responsibilities** (D57, D64). The two rows are signed (#419):

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | A room's workstation: what agents have put there by name | The room | One for all its agents | With the room. It clears what it holds, and what it only points to weakly never kept anything alive |
  | A room's commands, memory, events, viewer and code runner | The room | One for all its agents | With the room |

  The code runner and the DevOps part end first, then the viewer, commands, workstation, events and memory. Each lets
  go of what it only borrows. A second cleanup does nothing, and a later call raises (*recovered*, read).
- **How we'll know:** each kind's list is its own set, and the static list has no command that creates, links or runs
  code. A name off the list, or wrong arguments, is refused and nothing runs. A spell bound after the link can be
  fetched with no refresh. A running call keeps its target while another agent selects one. A removal waits for a
  running call. The ways of holding. Nothing the room held stays alive once it ends.
- **Known differences:**
  - Not every rule holds in every command yet: #419, #425, #428 and #590.
  - D52 isn't fully kept in the static room yet (#428). Its three `describe_spell_status_` commands are in no other
    room, although a capability room is to have what a static one has (no ticket).
  - Hooks around commands misfire when two agents share a room (#285).
  - An event and a memory record hold maps, and have no cleanup (D57, D64; no ticket).
  - Findings about this part are held privately until repaired.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** every command of every room, in `canvases/nexus_commands.md`.
- **Why:** `decisions/INDEX.md`, D27 and D52; #274, #339 and #428; the canvases of rooms and of commands (#450).

### Component: Codegen Internal Engine

- **Signed off:** Not yet, but for the lines that name a decision or a ticket.
- **Job:** Checks and runs the code that an agent writes in a codegen room, and gives the checks and the builtins for
  publishing code as a module. Only a codegen room has one. It decides no access rule, writes no record, and is no
  sandbox.
- **Promises:**
  - A codegen profile limits the Python that a room may run. What it says about conduits and spells doesn't hold for
    room code yet (D31, #338).
  - Room code gets `viewer`, `workstation`, `target`, `command` and `codegen`, under `safe` too (signed, #337).
  - Agents add code as modules that Melder builds, through a codegen room. Melder takes none of the user's own
    modules into its care, and replaces none (D42).
  - The source is checked before anything is built or run, and refused code doesn't run (*recovered*, read).
  - Under `safe`, `hybrid` and `precision`, `open` is refused. `import` and `__import__` answer to one import rule,
    before the run and during it (signed, 2026-10-25, epic codegen_room_policy_defects).
  - A request that names a world for which the room holds no rules runs under the `safe` rules (*recovered*, run).
  - What the code puts in `result` comes back, and what it prints, up to 65,536 characters unless the room sets
    another limit or turns this off. The program's own output isn't redirected (signed, #337).
  - Every run has an id. A failure in room code says the line, the run that the line is from, and its text. The room
    keeps the source of every run that passed the check until the room is removed (signed, #339).
  - Each run starts with fresh names. What a later run needs goes on the workstation (*recovered*, read).
  - A module is checked before it's published. Its name is refused when it's loaded already, is Melder's, the
    standard library's or an installed package's, or lies outside what the rules allow. It gets the room's builtins
    (signed, 2026-10-25). When its code raises, nothing of it stays loaded (*recovered*, run).
- **What people see:**
  - A refusal is an answer: not accepted, and why. It names the first fault only. The answer of `validate_codegen`
    has no run id (*recovered*, run).
  - A failed run is an answer too, and what the code did before stays done (*recovered*, read). Only an `Exception`
    comes back in the answer; other errors reach the caller (*recovered*, read).
  - Code that Python reads but can't compile, such as `return` outside a function, passes the check. The run then
    raises `SyntaxError` and gives no answer (*recovered*, run).
  - Every profile refuses `async` code, `global` and `nonlocal`. `safe` also refuses `super().__init__()` and
    `type(x)` (*recovered*, run).
  - A published module is checked as if it ran in the room, but has only the builtins: `workstation` in it raises
    `NameError` (*recovered*, run).
  - A room listener that raises at the end of a run takes the place of the answer, and the run's work stays
    (*recovered*, run).
- **Always holds:** Check, then build the names, then compile and run. Room code never holds the engine, only
  `codegen`. The commands write the records of a run, never the engine (*recovered*, read).
- **Used by, and uses:** Used by the codegen room's three code commands, and by room code through `codegen`; nothing
  else. Uses the Rift's codegen rules, the room's viewer, workstation, commands and events. Publishing goes through
  the Crystallizer's built modules.
- **Threads** (D62, D63): one engine for each codegen room, for all its agents. One lock is held for a whole
  request, so a room checks or runs one thing at a time (#323, open). The room's command lock isn't held while a
  script runs, so its other commands go on (signed, #274).
- **Cleanup, one of its responsibilities** (D57, D64):
  - It holds its checkers, the builder of a run's names, a compiler, a runner, a monitor and the kept sources. It
    borrows the Rift and the room. Each request has its own context, names, printed text and result.
  - The room ends it, before the rest of the room, and it waits for a running script. It ends the monitor, empties
    the kept sources and lets the rest go. A second cleanup does nothing, and a later call raises (*recovered*, read).
  - A published module stays loaded after the room ends (*recovered*, run; #344). A function kept on the workstation
    keeps its run's names alive until it's let go (*recovered*, read).
- **How we'll know:** refused code builds and runs nothing. Each denied builtin and import is refused, before and
  during a run. The answer's keys for a good, refused and failed run, and the quoted line. The print limit. Each
  refused module name, and nothing left after a failed publish. Runs take turns while other commands go on. Nothing
  the engine held stays alive once the room ends.
- **Known differences:**
  - A script and a waiting check can stop each other for good (#593).
  - `Nexus.cleanup` waits for a running script past its time limit, although it's meant to log that and go on (#274;
    no ticket yet).
  - Its cleanup ends only the monitor. Its other parts, and the objects of each request, are only let go (D57, D64;
    no ticket).
  - Findings about this part are held privately until repaired.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** the checks, one by one, in `canvases/nexus_room_code.md`.
- **Why:** `decisions/INDEX.md`, D31 and D42; #337 and #339; the owner's decisions of 2026-10-25; the canvas of room
  code (#452).

## Evidence

Paths are below `src/melder/nexus/rift/` unless they say otherwise. "Probe" means a small script run on 0.2.8431
against a real Nexus and real rooms; the scripts were session scratch files.

### RiftSpace Workstation And Command Surface

- Command lists: `command_system/command_system.py:139-166`, `static_command_system.py:63-68` and `771-791`,
  `capability_command_system.py:1726-1749`, `codegen_command_system.py:2335-2361`. Probe: static 21, capability 69,
  codegen 62, 88 in all; research 0, 21 and 34; only static lists the three status commands.
- Weak and strong: `rift_space/static_rift_space.py` (the workstation's default), `rift_space/workstation.py:829-844`.
  Probe: a text bound in a static room raises `TypeError`; in a capability room it's kept.
- Errors: `command_system.py:320-323` (no DevOps part), `1934-2019` (rule checks), `2287-2308` (the world's name).
- Removal waits: `command_system.py:1653-1715`, `workstation.py:763-793`, and
  `tests/component/melder/aether/test_rift_component_gate_drains_before_teardown.py`.
- Work stays done: `command_system.py:1246-1260` has no step back. Static result: probe, the method had run.
- Failed bind: `workstation.py:831-844`; probe, the old name was gone. `cleanup_target`: `workstation.py:661-694`;
  probe, `cleanup` and `close` both ran and the name stayed.
- Records: `command_system.py:1702-1712`, `1783-1821`, `1877-1895`; `codegen_command_system.py:672-683` and
  `812-821`. Probe: a failed command left none, a failed run left one. The two-world case is run on the canvas of
  rooms, point 29.
- Listeners: `rift_space/event_system/rift_event_system.py:254-257`; `rift_space/memory_system/rift_memory_system.py`
  around `398-400`; probe, the caller got the listener's error and the script's work was there. That later listeners
  are skipped is run on the canvas of rooms, point 27.
- Values never ended: `workstation.py:207-235`; probe, a bound object's `cleanup` wasn't called at the room's end.
- End order: `rift_space/rift_space.py:277-342`, `codegen_rift_space.py:171-188`, `capability_rift_space.py:135-154`.
- No cleanup on the two records: canvas of rooms, point 26 (read).

### Codegen Internal Engine

- Order and lock: `codegen_system/codegen_system.py:345-369`; `validation/codegen_validator.py:169-232`.
- No rules for the world: `codegen_system.py:503-553` and `588-620`; probe, `frame_name="nowhere"` was accepted.
- Print: `namespace/codegen_output_capture.py:123-199`, `namespace/strategies/codegen_builtins_strategy.py:127-128`.
- First fault only and no run id: `codegen_validator.py:180-232`, `validation/codegen_validation_result.py:301-310`;
  probe.
- Compile and other errors: `codegen_system.py:366`, `execution/codegen_executor.py:128-146`; probe,
  `return 1` raised `SyntaxError` and `raise SystemExit(3)` reached the caller.
- Refused shapes: `validation/strategies/codegen_ast_structure_strategy.py:108-138`; probe for `async`,
  `super().__init__()` and `type(1)` under `safe`. `global` and `nonlocal` under `full_access` are run on the canvas
  of room code, point 10.
- Publishing: `command_system/codegen_command_system.py:926-1019` and `1088-1167`; probe, the module had no
  `workstation`, and after its failure it wasn't in `sys.modules`.
- A raising listener: probe.
- Threads: probe, a second `execute_codegen` waited for a running script; `list_conduit_ids` didn't.
- Cleanup: `codegen_system.py:163-194`; probe, after the room's end its validator, reporter, builder, compiler and
  executor weren't cleaned, and the published module was still in `sys.modules`. Nothing in `src` calls
  `SyntheticModule.clear_import_registry` (`src/melder/crystallizer/synthetic_module.py:1592-1618`).
- `Nexus.cleanup`: `src/melder/nexus/nexus.py:319-353`, `codegen_system.py:176`; probe, with a drain limit of 0.5 s it
  returned only when the script ended, after 3 s.
