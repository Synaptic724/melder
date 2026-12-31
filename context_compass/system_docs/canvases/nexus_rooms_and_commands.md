<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: Nexus rooms: the Rift and its room

**Signed off:** By the owner, 2026-12-31, by voice (#450): the sheet as it stood at commit 52f60a7fc.

**Out of date since:** #594 (0.2.8396) made a room live. What this sheet says about a room that waits for a
refresh is no longer so, and is still to be corrected.

The 19 modules and 21 classes of story #450 that aren't the command system, as they are today, at source 0.2.8394.
The command system's classes stand in `nexus_commands.md`. A canvas says what an object does, why it was built like
that, who relies on it, and what looks odd. It changes nothing. What the part has to do stands in its design patch
until it's signed off and built: `component_design_patch_nexus.md`, in `../patches/active/466_sort_the_design_docs/`
(signed 2026-12-30 for the access rules and cleanup; its lines on threads are a draft), and in
`../patches/active/419_room_access_rules/`.

- **Read by** a reading helper of melder_architect on 2026-12-30, at commit 35cc52fd4 (nothing under
  `src/melder/nexus` changed up to 0595e70bb). Read to their end: `rift.py` and every module under `frame_link/`,
  `projection/`, `rift_gate/`, `rift_gate_controller/` and `rift_space/`. Read in part: `nexus.py` (activation,
  cleanup, making, linking and ending a room, building and refreshing projections, target checks and budgets),
  `nexus_frame_manager.py` (what a room reaches and creates), and the parts of `command_system.py` that touch the
  workstation, the gate and memory. Not read: the views and the code of a codegen room (`nexus_views.md`,
  `nexus_room_code.md`). Where a line comes from a run, it says so; the runs were throwaway scripts outside the
  repository. melder_architect then read the sheet and ran 2, 3, 7, 12, 20 to 22, 24, 29 and 30, and the handed-out
  conduit under `Rift`, again with a probe of its own. All held.
- **A reason** is a decision of the owner with its day, or the fault that something prevents. Some come from a
  class's own text or from an epic or task (a file in `context_compass/tickets/`). When nobody knows one any more,
  the sheet says so. A D-number stands in `../design/decisions/INDEX.md`.
- **What looks odd** has a number that never changes, so that a ticket can name it.
- **The words:** a **world** is a frame. A **room** is a Rift's working space. To **link** a world is to give a
  Rift access to it (not a link between conduits). The **compiled rules** are the yes and no answers made from a
  world's access rules and records; a **projection** holds one copy of them. A **ticket** is what a call holds at
  the Rift's gate. The **target** is the name on the workstation that the target commands work with.

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `Rift` | One agent's way in: linked worlds, one room, the compiled rules | 1 to 8 |
| `FrameLinkContract` | For one linked world, which named rule set the room reads | 9 |
| `FrameLink` | The identity of one thing that a view lists | nothing new |
| `FrameProjectionSet` | One world's three projections, replaced together | 10, 11 |
| `ViewProjection` | The compiled rules as the viewer reads them | see 10 |
| `CommandProjection` | The compiled rules as the commands read them | 12 |
| `CodegenProjection` | The compiled rules as the codegen engine reads them | see 10 |
| `RiftGate` | Counts who is inside, so that a rules change or a removal can wait | 13, 14 |
| `RiftGateDrainTimeoutError` | The error of a wait that ran out of time | nothing |
| `_RiftGateHolder` | How deep each thread is inside one gate | nothing |
| `RiftGateController` | Nexus's list of the gates, one for each Rift | 15 |
| `RiftSpace` | The room: viewer, commands, workstation, events, memory, hooks | 16, 17 |
| `StaticRiftSpace` | The room for an agent that should change less | 18, 19 |
| `CapabilityRiftSpace` | The room that also creates and links | see 17 |
| `CodegenRiftSpace` | The room that also runs code | see 17 |
| `Workstation` | Named objects and methods that the room holds; one is the target | 20 to 25 |
| `RiftDevOpsSystem` | Incidents and owed checks for a capability or codegen room | nothing |
| `RiftEvent` | One thing that happened in a room | 26 |
| `RiftEventSystem` | Sends events to whoever listens | 27, 28 |
| `RiftMemory` | The record of one finished step | see 26 |
| `RiftMemorySystem` | Counts steps and builds the records | 29 to 31 |

**New finds:** 1, 2, 5 to 7, 10, 12, 14, 15, 17, 19 to 31. **With a ticket:** 3 (#312, in part), 13 (#284).
**Decided:** 9. **Stays like that:** 11. **Known before, without a ticket:** none.
**Kept out until it's repaired:** 4, 8, 16, 18.

**Already in another sheet, and not numbered again here:** rules committed while Nexus is deactivated never reach
open rooms (`nexus_core.md` 1); a rules change opens a gate that somebody had closed (`nexus_core.md` 2); a managed
world uses up the one world that may be linked (`nexus_core.md` 5); two threads can use one `RiftConfiguration`
(`nexus_core.md` 29); nobody cleans a view's helpers and links (`nexus_views.md` 4); views don't follow what the
application adds and ends (`nexus_views.md` 9 to 11); what a room holds stays usable after its world or conduit is
closed to commands (`nexus.md` 5).

## The objects

### `Rift`

- **What it does:** It's one agent's way into the application. `Nexus.create_rift` builds it with one room and no
  world. `create_frame_link(name)` links a world later. After that the room's viewer, commands and workstation work
  on that world, as far as its rules allow.

  ```python
  rift = nexus.create_rift(configuration=nexus.create_rift_configuration().with_space_type("capability"),
                           rift_name="clerk")
  rift.list_assigned_frame_names()           # ()
  rift.create_frame_link("shop")
  rift.list_assigned_frame_names()           # ('shop',)
  rift.get_selected_contract_names("shop")   # {'view': 'default', 'command': 'default', 'codegen': 'default'}
  ```

  A link is refused unless the world's name is on Nexus's list (by default only `default`), the world is
  `rift_enabled` (a codegen room also needs a dynamic, AI-native one), it has a descriptor, its rule set `default`
  fits its records, and the budget has room (by default one linked world for all rooms together). A managed world
  is checked by the mode instead of the list.

  When calls cross: a removal waits for calls inside and refuses new ones. A rules change closes the gate, waits,
  rebuilds that world's rules and opens; a new call waits meanwhile (or raises, in the entry mode `raise`). If a
  call stays inside longer than the wait (30 s by default), the change is committed, the refresh raises and no room
  is refreshed. Two links of one world publish one link. For two worlds see 1; for a link beside a read see 11.
- **Why it's like that:**
  - *Making a room and linking a world are two steps* (epics of 2026-04-08 and 2026-04-18). A room can exist before
    a world is chosen, and nothing is built unless somebody asks.
  - *One room for each Rift, fixed when it's made* (task `implement_rift_single_space_invariant`, 2026-04-18). The
    tickets call it the intended rule and give no further reason.
  - *Several agents may use one Rift at the same time* (the owner, 2026-11-08, #274). What they do to each other's
    names and targets is theirs to sort out (D2).
  - *The budget is taken before the link is published* (BUG-055). Two rooms could both pass a limit of one.
  - *Ending waits for the threads inside* (#274). *A direct `cleanup()` does the whole job* (D79, 2026-12-29,
    #495). Before, it cleaned the room and told nobody.
  - *The lock is kept after cleanup* (#274). A link or refresh that a removal overtakes checks under it.
- **Who relies on it:** `Nexus`, which makes, keeps and ends it. The room, its viewer and its commands, which ask it
  for the projections. The user's program and agents.
- **How it ends:** It holds its configuration, gate, room, one link and one projection set for each linked world,
  its metadata, its logger and Nexus. It owns all but Nexus, which it borrows. `Nexus.remove_rift`,
  `rift.cleanup()` and `Nexus.cleanup` end it; a failed `create_rift` cleans what it built. First the gate is closed
  and the calls inside are waited for (not the caller's own). Then the Rift leaves Nexus and is marked, a managed
  world that no room needs ends, and the room, configuration, gate, projection sets, links and logger are cleaned,
  in that order. A wait that times out raises; the Rift stays registered with its gate closed, and the call can be
  repeated. A second cleanup returns. A later call raises "Rift has already been cleaned." Conduits and objects that
  it handed out keep working (a conduit still melds after `rift.cleanup()`; run on 2026-12-30), though the signed
  design entry says that nothing a room handed out works after it ends.
- **What looks odd:**
  1. **Two links of different worlds at once can lose one world's rules.** Both worlds are listed, and every read of
     one raises "Projection set for frame 'second' was not found." A link builds rules for the worlds it sees when
     it starts, then replaces all the room's rules with those (`rift.py:875-897`, `967-969`). A later link or a
     rules change of that world puts them back. For leaving it: a room mostly links its worlds once, at its start.
     *Run on 2026-12-30, with the order of the two forced; the repair from reading.*
  2. **A link that fails while the rules are built stays half done.** The link is published first, then the rules
     of all linked worlds are built (`rift.py:807-832`). Two worlds allowed, the first ended with
     `Aether().get_frame("first").cleanup()`: linking `second` raises the first one's error. `second` is listed and
     counted, and every read of it raises. Linking again raises the same; a rules change of `second` repairs it.
     The class text says a failed link never leaves a half-built Rift. For leaving it: it takes a world that has
     already gone. *Run on 2026-12-30.*
  3. **A room isn't told when a linked world ends.** The world stays on its list and in the budget: by default no
     room can link another world until this one ends ("Multiple target frames are disabled"). The viewer raises,
     and asking for the root says "was not found". After a new world under the same name, that command says
     "disabled" until the room links it again. `Rift.on_nexus_frame_disposed` only writes a log line, and nothing
     calls it. The signed design entry says a room ends when its world ends. #312 asks about managed worlds. For
     leaving it: closing the room frees the budget. *Run on 2026-12-30.*
  4. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  5. **A world can't be unlinked.** No method takes a world off a Rift; only ending the Rift does. So a room keeps
     its place in the budget for its whole life. For leaving it: a room is cheap to close and open again. *From
     reading.*
  6. **`is_active` decides nothing.** With `auto_activate_on_program` off, a new room says `is_active` False, links
     a world, shows its spells and hands out its root. `mark_inactive` has no caller. For leaving it: nothing
     relies on the mark. *Run on 2026-12-30; the caller from reading.*
  7. **A `create_rift` that fails cleans the caller's configuration.** With a name that is taken, the call raises. A
     second try with the same object and a free name raises "RiftConfiguration has already been cleaned." The Rift
     keeps the caller's object, not a copy, though its text calls it a snapshot, and the failed Rift cleans it
     (`nexus.py:1228-1233`). For leaving it: a new configuration costs one call. *Run on 2026-12-30.*
  8. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.

### `FrameLinkContract`

- **What it does:** One for each linked world. It holds which named rule set the room reads for views, commands and
  room code: today always `default` in all three. When calls cross: the locked reads and `cleanup` take turns; a
  rules change doesn't change it.
- **Why it's like that:**
  - *A world can have several rule sets, and a Rift is to choose one* (D45, 2026-04-11). None can choose yet
    (#427), so all read `default` (#423). Before, a room read a copy, and later changes of `default` reached no room.
- **Who relies on it:** `Rift`, which makes it and asks it for the names when projections are built.
- **How it ends:** It holds ids, the world's name, three rule-set names, metadata and a lock, owns them all and
  borrows nothing. The Rift's teardown cleans it, after the projection sets. The lock is kept (#271), so that a
  locked read or a second cleanup finds the mark. A later locked read raises "already been cleaned". The four plain
  properties don't take the lock and can raise `AttributeError` in a race (`src_components.md` lists it as open).
- **What looks odd:**
  9. **The choice it stands for doesn't exist yet.** The three names are constants, and
     `get_selected_contract_name`, `describe`, `clone` and `metadata` have no caller in `src`. `src_components.md`
     still says that a room reads a set with the world's name; the code says `default`. For leaving it: this is
     where the choice goes (D45, #427). *From reading.*

### `FrameLink`

- **What it does:** A view's lists are made of these: the id, world, kind (`frame`, `conduit` or `spell`), source id,
  display name and a little metadata of one thing. `link_id` is `"<world>:<kind>:<source id>"`. It holds no object
  of the application. When calls cross: its reads take no lock; a rules change doesn't change one already made.
- **Why it's like that:**
  - *Identity only,* so that a view's answer can be handed on; acting goes through a command (class text).
  - *Its lock is deleted last* (the owner, 2026-11-08, #271). Nobody in Melder cleans a link from two threads.
- **Who relies on it:** `ViewFrame` makes them; the viewer and `ViewConduit` hand them out.
- **How it ends:** It holds strings, a metadata copy and a lock, owns them and borrows nothing. Nobody in Melder
  cleans it; whoever received it may (`nexus_views.md` 4). `cleanup` clears the fields under the lock and then
  deletes the lock. A later read raises "already been cleaned". A second call returns, but one that looks for the
  lock after it was deleted raises `AttributeError` (said in its text).
- **What looks odd:** Nothing new.

### `FrameProjectionSet`

- **What it does:** Holds the view, command and codegen projections of one world, plus an id for this build. `Nexus`
  builds it: it reads the world's rule sets, checks them against the records, compiles once, and gives each
  projection its own copy. When calls cross: a rules change waits at the gate, then replaces only that world's set
  and cleans the old one. A link replaces every set without waiting (11). Readers take no lock.
- **Why it's like that:**
  - *The three are swapped as one unit,* so that a room's view answers and command answers come from the same rules
    (class text).
- **Who relies on it:** `Rift`, which keeps one for each linked world. The viewer, commands and engine ask the Rift
  each time; nothing is pushed into them, though `src_components.md` says the Rift applies projections to them.
- **How it ends:** It holds three projections, the world's name, the build id and metadata, and owns them. The Rift
  cleans it when a link or rules change replaces it, and in its teardown, after the room: view, command, codegen,
  then its own fields. A later read raises. A second call returns.
- **What looks odd:**
  10. **The three projections are the same thing three times.** One descriptor; the rule configuration cloned three
      times; one compiled result cloned three times, and its 28 fields read equal. The class texts give each
      consumer its own shape as the reason. Nothing reads the build id that they speak of. For leaving it: the three
      can grow apart later. *Run on 2026-12-30 for the equality; from reading for the id.*
  11. **A link cleans the old rules under another agent's read.** A link rebuilds every linked world's rules without
      closing the gate. While one thread linked the same world again 300 times, 491 of about 6,000 viewer reads of
      another thread raised "already been cleaned". A read changes nothing, and a retry works. For leaving it: the
      viewer's class text says exactly this (#274, the owner, 2026-11-08). *Run on 2026-12-30.*

### `ViewProjection`

- **What it does:** The viewer's copy of a world's compiled rules, with the rule configuration and a reference to the
  world's live descriptor. When calls cross: a rules change waits for reads inside; a link doesn't (11). The
  descriptor under it changes as the application changes (`nexus_views.md` 9 to 11).
- **Why it's like that:**
  - *Command access used to go through the viewer's state,* so the three were split (epic
    `separate_view_command_and_codegen_projection_runtime`, 2026-04-18).
  - *The rules are a detached copy,* so that they don't move in the middle of a call (class text).
- **Who relies on it:** `FrameViewer` and its helpers.
- **How it ends:** It holds the world's name, the descriptor, a rule configuration, the compiled rules and metadata.
  It owns the rules and the configuration and borrows the descriptor. Its set cleans it: rules first, then
  configuration. A later read raises. A second call returns.
- **What looks odd:** See 10.

### `CommandProjection`

- **What it does:** The commands' copy. A command that fetches asks it whether the world, the conduit and the spell
  are open. When calls cross: a rules change waits for running commands; a link doesn't (11).
- **Why it's like that:**
  - *A command check never depends on view state* (class text and the epic of 2026-04-18).
- **Who relies on it:** The command systems.
- **How it ends:** As `ViewProjection`: it owns its rules and configuration, borrows the descriptor, and its set
  cleans it.
- **What looks odd:**
  12. **A conduit made after the link is refused as "disabled".** The compiled rules list the ids that existed then.
      An open room's `get_conduit_by_id` for a new lesser conduit raises "Command access to conduit '...' is
      disabled in frame 'shop'", while a new room gets it. The message names no refresh. A rules change, another
      link or `rift.refresh_runtime_projections()` fixes it; no command calls the last one. That new and deleted ids
      need a refresh was settled with the named lesser conduits (epic of 2026-09-06). For leaving it: making a
      lesser conduit then never waits on a room's gate. *Run on 2026-12-30.*

### `CodegenProjection`

- **What it does:** The copy for the engine that checks and runs room code. When calls cross: as the set.
- **Why it's like that:**
  - *The engine got its own before it was built,* so that it wouldn't lean on the viewer's (epic of 2026-04-18 and
    class text).
- **Who relies on it:** `CodegenSystem`, through `Rift` (`nexus_room_code.md`).
- **How it ends:** As `ViewProjection`: it owns its rules and configuration, borrows the descriptor, and its set
  cleans it.
- **What looks odd:** See 10.

### `RiftGate`

- **What it does:** Each agent call into a Rift takes a ticket at its gate and gives it back. There is one ticket for
  each thread inside, not for each call. A rules change closes the gate for a while (`close`, then `open`); a removal
  closes it for good and waits (`close_and_wait_until_free`). While it's closed for a while, a newcomer waits (entry
  mode `wait`, the default) or is refused (`raise`). A thread that is inside passes again in both cases.
- **Why it's like that:**
  - *The gate was added so that a change can hold a room* (epic `rift_gate_and_rift_gate_controller`, 2026-04-18).
  - *A thread inside always passes again* (#274). The close is waiting for it to leave, so stopping it would freeze
    both. For the same reason a removal doesn't wait for its own caller.
  - *The ticket is taken before the state is read* (fix of 2026-07-12). With two steps, a refresh could see nobody
    inside while a call was about to start.
- **Who relies on it:** `Rift`, `RiftSpace`, `Workstation`, the viewer and the commands, for their doors. `Nexus`, for
  refreshes and removals.
- **How it ends:** It holds a lock, an event, the ticket queue, a depth per thread and two marks; it owns them and
  borrows nothing. The Rift's teardown cleans it, after the room; the controller's cleanup cleans any still listed.
  It marks itself closed, wakes waiting threads, drops the tickets and deletes its fields. A ticket given back
  afterwards is ignored; a new call raises "already been cleaned". A second call returns.
- **What looks odd:**
  13. **A rules change made from inside a room waits for itself.** The refresh closes the gate and waits until it
      holds no ticket, the caller's own included (`nexus.py:2980-3011`), so it raises after 30 s by default. The
      rules are committed, open rooms keep the old ones, and the error says to refresh each room from outside. A
      test pins that message, though `src_components.md` still says that none does. #284. For leaving it: rules are
      mostly changed by the program, outside any room. *From reading.*
  14. **Three of its calls have no caller in `src`:** `admit`, `wait` and `register_ticket`, the older two-step way
      in. For leaving them: the gate's unit test uses them. *From reading.*

### `RiftGateDrainTimeoutError`

- **What it does:** A `RuntimeError` for a wait that ran out of time, with `threads_inside`.
- **Why it's like that:**
  - *A removal must tell a timeout from every other gate error* (class text).
- **Who relies on it:** `Nexus`, in `remove_rift` and `cleanup`.
- **How it ends:** It holds one number and owns nothing that needs ending. No call ends it.
- **What looks odd:** Nothing.

### `_RiftGateHolder`

- **What it does:** For each thread, how many times it has come into one gate without leaving. Each thread only
  sees its own number, so no two threads can cross on it.
- **Why it's like that:**
  - *A second entry of a thread needs no lock* (class text, #274).
- **Who relies on it:** `RiftGate`.
- **How it ends:** It holds one number per thread and has no `cleanup`. The gate owns it and drops it in its own
  cleanup.
- **What looks odd:** Nothing.

### `RiftGateController`

- **What it does:** Keeps the gates of all Rifts by Rift id. A missing id is a no-op or zero, not an error. When calls
  cross: the list is under a lock, and a Rift may go away while a refresh walks it.
- **Why it's like that:**
  - *Nexus gets one place that reaches every gate* (epic of 2026-04-18).
- **Who relies on it:** `Nexus`.
- **How it ends:** It holds a lock and the map of gates. It owns the map; each gate is its Rift's. `Nexus.cleanup`
  cleans it, after the rooms and the policy, and it cleans whatever gates are still listed. `remove_rift` only takes
  a gate off the list. A later call raises. A second cleanup returns.
- **What looks odd:**
  15. **Two pairs of methods do the same.** `enable_all` and `disable_all` only call `enable_all_rift_gates` and
      `disable_all_rift_gates`, and Nexus uses the long names. For leaving it: harmless. *From reading.*

### `RiftSpace`

- **What it does:** The room. It builds and holds the viewer, command system, workstation, event system and memory
  system. It also keeps **hooks**: callbacks without arguments that run before or after a command, a view read or
  a codegen call. A hook before an action that raises stops that action.

  ```python
  key = space.register_action_pre_hook("command", "execute_target_method", ask_the_user)
  space.unregister_action_hook(key)
  ```

  When calls cross: hooks are read when a call starts and when it ends, so one added meanwhile can run after the
  call but not before it. A removal waits at the gate for calls inside. A teardown that didn't wait (`Nexus.cleanup`
  past its time limit) makes a running call meet cleaned parts.
- **Why it's like that:**
  - *A room is a container of policies and features, and the user decides how tools work with it* (D51,
    2026-12-24).
  - *The kind of room says how much an agent may change* (D52, 2026-12-24).
  - *Each kind replaces the method that builds the command system,* so `space.command_system` stays one name, and a
    room that may not do something doesn't have the command (class text).
  - *It hosts the viewer and keeps no rules itself;* the viewer asks the Rift each time (`nexus_views.md`).
  - *It marks itself cleaned and cleans its parts after letting go of its lock* (#274). Agent calls take a part's
    lock and then the room's.
- **Who relies on it:** `Rift`, which makes and ends it. Agents and users.
- **How it ends:** It holds its ids, name, metadata, lock, five parts, hook lists and the Rift's gate. It owns all
  but the gate, which it borrows. The Rift's teardown cleans it first: mark, viewer, command system, workstation,
  event system, hook lists, metadata, memory system. A hook scope that outlives the room skips its exit. A later
  property call raises "already been cleaned". A second call returns.
- **What looks odd:**
  16. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  17. **Several texts are behind the code.** `RiftSpace` says a codegen room has the capability room's commands and
      is "to be" the codegen room; `CodegenRiftSpace` speaks of placeholder seams. A hook after an action is said to
      see outcomes, but a hook gets no arguments. `CapabilityRiftSpace` is marked internal for agents, while the
      other rooms are public. For leaving them: only texts. *From reading.*

### `StaticRiftSpace`

- **What it does:** The room for an agent that should change less. It uses `StaticCommandSystem` and
  `StaticFrameViewer`, has no DevOps system, and its workstation holds weakly by default. Calls cross as in
  `RiftSpace`.
- **Why it's like that:**
  - *It uses the objects that exist and creates none; it can change what is inside them* (D52, 2026-12-24). A room
    that only looks was turned down.
  - *Weak by default,* so that a watching room doesn't keep alive what it watches (task of 2026-04-11).
- **Who relies on it:** `Rift`, for the kind `static`, which is the default.
- **How it ends:** It adds no field of its own. It owns, borrows and ends as `RiftSpace` does.
- **What looks odd:**
  18. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  19. **Its text promises more than the room does.** It says that a static room cannot change the world it observes.
      D52 says it can change what is inside objects, and `execute_target_method` does. For leaving it: only a text.
      *Run on 2026-12-30.*

### `CapabilityRiftSpace`

- **What it does:** Adds `CapabilityCommandSystem` and one `RiftDevOpsSystem`. The viewer and the strong workstation
  default are the usual ones. Calls cross as in `RiftSpace`.
- **Why it's like that:**
  - *Creating and linking, but no code* (D52). Once a caller holds a conduit, deeper work is done on the conduit and
    not through more commands (class text).
- **Who relies on it:** `Rift`, for the kind `capability`.
- **How it ends:** It also owns its DevOps system. It cleans that first, then ends as `RiftSpace` does, which also
  says what it borrows. A second call returns, and a later property call raises.
- **What looks odd:** See 17.

### `CodegenRiftSpace`

- **What it does:** Adds `CodegenCommandSystem`, one `CodegenSystem` (`nexus_room_code.md`) and one
  `RiftDevOpsSystem`. Calls cross as in `RiftSpace`.
- **Why it's like that:**
  - *The most open kind, and it runs code* (D52). It has fewer manual commands than capability, so that one mistake
    has fewer ways into the application (class text).
- **Who relies on it:** `Rift`, for the kind `codegen`.
- **How it ends:** It also owns the codegen system and the DevOps system. It cleans them in that order, then ends as
  `RiftSpace` does. A second call returns, and a later property call raises.
- **What looks odd:** See 17.

### `Workstation`

- **What it does:** The room's shelf. It keeps values by name in three stores (objects, attributes, methods) and has
  one target. It never looks anything up in the application. Step by step:
  1. `bind_object`, `bind_attribute` or `bind_method(name, value)` puts a value in that store, in place of an old one
     with that name.
  2. `set_target(name)` picks the target. `store=` is needed when two stores have the name.
  3. `call_target(*args, bind_as_name=...)` calls the target and can keep the result. The command
     `execute_target_method(method, ...)` calls a method of the target instead.
  4. `cleanup_target()` calls `cleanup`, `close` and `dispose` on the target, as far as it has them, and unselects
     it. Other method names can be given.
  5. `release(name)` takes a name off; `clear_target()` only unselects.

  ```python
  ws.bind_object("till", till)
  ws.set_target("till")
  commands.execute_target_method("sell", 4, bind_as_name="total")   # 4
  ws.bind_method("sell", till.sell)                                 # a capability room, so held strongly
  ws.set_target("sell", store="methods")
  ws.call_target(6)                                                 # 10
  ws.set_target("till", store="objects")
  ws.cleanup_target()                                               # calls till.close()
  ```

  A room works on the same object as the application: its `till` is closed too. *Run on 2026-12-30.*

  How a value is held (`weak_ref=None` takes the room's default; `True` or `False` overrides it):

  | Room | Default | What that means |
  | --- | --- | --- |
  | Static | Weak | The room doesn't keep the value alive. A value that can't be held weakly raises |
  | Capability | Strong | The value lives as long as the name, also after the application let it go |
  | Codegen | Strong | As capability |

  When calls cross: agents share the names and the one target, and one can change them under another. The lock is
  never held while agent code runs. `call_target` calls the target chosen when it started, and `cleanup_target`
  leaves a target that somebody else chose meanwhile. A removal waits for a running call. So does a rules change,
  and a call that stays longer than its wait makes the change raise (see `Rift`).
- **Why it's like that:**
  - *It keeps and uses what was put there; finding things is the command system's work* (the owner, 2026-04-11).
  - *Weak by default in a static room, strong elsewhere* (task of 2026-04-11). An explicit weak bind that can't be
    done raises and never becomes strong.
  - *One for each room, shared by its agents* (the owner, 2026-11-08). No lock over agent code (#274).
- **Who relies on it:** The command system, which reads the target and stores results. Room code. Agents.
- **How it ends:** It holds six stores (strong and weak for each kind), the target, the default, a lock, the gate and
  the room's event sender. It owns the stores and the lock. It borrows the gate, the sender and every value put
  into it. The room cleans it, after the command system: it empties the stores and cleans none of the values. A
  later call raises "Workstation has already been cleaned." A second call returns.
- **What looks odd:**
  20. **In a static room many results can't be kept, and the error comes after the work.**
      `execute_target_method("add", "tea", bind_as_name="answer")` adds the item, then raises `TypeError`: a text
      can't be held weakly. By Python's rules the same goes for numbers, lists, dicts, tuples and `None`.
      `bind_result_weak_ref=False` avoids it. For leaving it: a weak default is the point of a static room. *Run on
      2026-12-30 with a text.*
  21. **A bound method held weakly is gone at once.** In a static room `bind_method("total", basket.total)`
      succeeds, and `get` then says "not found": the method object lives only as long as the call. For leaving it:
      `weak_ref=False` keeps it. *Run on 2026-12-30.*
  22. **A bind that fails drops the old value.** `bind_object("basket", "text", weak_ref=True)` raises; the old
      `basket` is gone and the target still names it: "Binding 'basket' was not found in 'objects'."
      (`workstation.py:834-844`). For leaving it: the bind raises, so the caller knows. *Run on 2026-12-30.*
  23. **An unknown store name is refused only after the call.** With `bind_as_store="things"` the method runs, then
      the name is refused. For leaving it: only a wrong argument leads there, and the error names it. *Run on
      2026-12-30.*
  24. **`cleanup_target` calls every name it knows, not the first.** An object with `cleanup`, `close` and `dispose`
      gets all three, and stays bound afterwards. For leaving it: the text says the methods run in order. *Run on
      2026-12-30.*
  25. **It swallows errors and reads another class's private map.** `except Exception: pass` when a weak name is
      cleared and when a "collected" event fails, and `WeakConcurrentDict._dict` to add the callback. The Python
      rules ask for neither. For leaving it: the event one runs while a value is collected, where no caller waits.
      *From reading.*

### `RiftDevOpsSystem`

- **What it does:** Behind the commands `devops_list_incidents` and `devops_validate_pending`. The command finds the
  conduit through the room's own checks and hands it over; this object reads the incidents of its Spellbook or runs
  the owed checks. When calls cross: it holds no lock over a read or a check; a check holds one creation-gate ticket
  for each spell, and a removal of the room waits for the command.
- **Why it's like that:**
  - *Agents reach DevOps through their room, not through `Conduit`* (D27, 2026-12-17, #379, #380). A static room
    changes less and has none.
- **Who relies on it:** `CapabilityCommandSystem` and `CodegenCommandSystem`.
- **How it ends:** It holds its own id, the ids of Rift and room, and a lock, and owns them. It borrows nothing for
  longer than a call: each conduit is passed in. Its room cleans it before the command system. A later call raises.
  A second call returns.
- **What looks odd:** Nothing found.

### `RiftEvent`

- **What it does:** One event: a type, the ids of Rift and room, the world if any, a payload, metadata and a time.
  Nothing changes it after it's made, so threads can read it together.
- **Why it's like that:**
  - *Fixed when it's made,* and it hands out copies of its maps, so that a listener can keep it (class text).
- **Who relies on it:** Listeners of the room. The workstation sends `binding_collected`; a codegen room also sends
  its validation and execution events.
- **How it ends:** It holds texts and its own copies of two maps. It has no `cleanup` and borrows nothing. Whoever
  received it keeps it, also after the room has ended, and its reads go on working.
- **What looks odd:**
  26. **The two records have no cleanup,** though `RiftEvent` and `RiftMemory` hold maps, and D57, D64 and the
      Python rules ask for one. For leaving it: they're handed to listeners, and Melder keeps none. *From reading.*

### `RiftEventSystem`

- **What it does:** Keeps the listeners of one room and calls each on the sending thread.

  ```python
  key = space.event_system.register_event_callback(print)
  space.event_system.unregister_event_callback(key)
  ```

  When calls cross: the listener list is copied under a lock, and listeners run without it, on whichever thread
  sends. A listener added during a send isn't called for that event.
- **Why it's like that:**
  - *Events go to outside listeners; the room keeps no queue and no thread,* so that a Rift doesn't become a
    scheduler (epic `rift_event_publication_and_subscription_model`, 2026-04-18).
- **Who relies on it:** The room, the codegen monitor, the workstation's weak names, and users.
- **How it ends:** It holds its ids, a lock and the listener list. It owns the list and borrows the listeners. The
  room cleans it after the workstation. A later call raises. A second call returns.
- **What looks odd:**
  27. **A listener that raises stops the ones after it, and the sender gets its error.** The second listener got
      nothing. A "collected" event of the workstation swallows it instead. For leaving it: the error isn't hidden.
      *Run on 2026-12-30; the swallowing from reading.*
  28. **Registering a listener takes no ticket,** here and in the memory system, while registering a hook does. The
      room's text says every agent door holds one. A removal can end the room under such a call. For leaving it: a
      registration is very short. *From reading.*

### `RiftMemory`

- **What it does:** The record of one finished step: world, action name, step and epoch numbers, metadata and time.
  Nothing changes it after it's made.
- **Why it's like that:**
  - *A record of what was done, not a queued action;* deferred actions stay outside Melder (story
    `implement_rift_memory_and_command_execution_records`, 2026-04-18).
- **Who relies on it:** Listeners of the memory system.
- **How it ends:** As `RiftEvent`: its own copy of one map, no `cleanup` (26), kept by the listener.
- **What looks odd:** See 26.

### `RiftMemorySystem`

- **What it does:** Counts steps and epochs for the room, holds a context (task, activity, mission, agent) that goes
  into each record, and hands records to listeners. When calls cross: a record is numbered and built under a lock,
  and listeners run after it, so two records can reach a listener out of step order.
- **Why it's like that:**
  - *One counter for the whole room,* so that records from different callers have one order (class text).
- **Who relies on it:** The command systems, which send one record for each successful command while somebody
  listens. A codegen room adds the source.
- **How it ends:** It holds counters, the context, metadata, a lock and the listener list. It owns them and borrows
  the listeners. The room cleans it last. A later call raises. A second call returns.
- **What looks odd:**
  29. **It remembers nothing.** Without a listener no record is made and no step counted. A command without a
      `frame_name`, such as a target command, leaves none unless exactly one world is linked: with none or two, a
      listener gets nothing. For leaving it: a record is handed out, not stored. *Run on 2026-12-30.*
  30. **A failing listener makes a command raise after its work.** The item was added, and the command raised the
      listener's error. For leaving it: the error is seen. *Run on 2026-12-30.*
  31. **The context is one for the room.** `update_context` sets it for everybody, so a record names whoever set it
      last. For leaving it: agents sort out between themselves what they share (D2). *Run on 2026-12-30.*

## The life of a Rift

| What happens | What the Rift does |
| --- | --- |
| Nexus is activated | Rooms may be made. By default: static, one linked world in all, only the name `default` |
| `create_rift` | Gate, room, registration, active mark. No world yet |
| `create_frame_link(world)` | Checks, takes the budget, publishes the link, rebuilds the rules of all linked worlds |
| A command, view read or workstation call | Takes a ticket; hooks; works; record; ticket back |
| The world's rules change | Nexus closes the gate, waits, rebuilds that world's rules, opens (13) |
| The application adds or ends something | Nothing, until a link, a rules change or a refresh (12) |
| A linked world ends | Nothing (3) |
| Nexus is deactivated | No new room or link. Open rooms keep reading and fetching (`nexus_core.md` 1) |
| `remove_rift` or `rift.cleanup()` | Gate closed, calls inside waited for, off Nexus, room and rules cleaned |
| The wait times out | Raises. Registered, gate closed to newcomers, can be repeated |
| `Nexus.cleanup` | All gates closed, one time limit, then every room cleaned |

## The life of a name on the workstation

| What happens | The name | The target |
| --- | --- | --- |
| A bind | Kept; an old value in that store is replaced | Unchanged: it points at a name |
| A weak bind that can't be done | The old value is dropped (22) | Still names it |
| `set_target` | Unchanged | That name |
| A call of the target | Unchanged; a result may be bound | Unchanged |
| A weakly held value is collected | Goes; the room sends `binding_collected` | Still names it: "not found" |
| `cleanup_target` | Stays | Unselected, unless another was chosen meanwhile |
| `release` | Removed | Unselected if it was this one |
| The room ends | All dropped; no value is cleaned | Gone |

## What the owner added

On 2026-12-30, said while the rooms were discussed. No D-number yet. Not built; a design draft stands under #428.

1. The commands are a command pattern: a set of actions that a room offers and the rules open or close (#428).
2. The outcome of the rules should be worked out once, as a layer over the runtime, so that no command applies the
   rules itself (#428).

**Still to work out,** by the team:

- Whether the commands become objects of their own, or stay methods on the room's command classes (#428).
- Whether an object that the room holds is checked again when the rules change (#428). The draft proposes that it
  stays held.
