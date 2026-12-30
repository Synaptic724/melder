<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: Nexus, the core and what it publishes

**Signed off:** Not yet. This is a draft.

The 21 modules and 21 classes of story #448, as they are today, at source 0.2.8393. A canvas says what an object
does, why it was built like that, who relies on it, and what looks odd. It changes nothing. What the part has to do
stands in its design patch, which is signed off only in part and not built in full: `component_design_patch_nexus.md`,
in `466_sort_the_design_docs`.

- **Read by** melder_design_eng (with a subagent) on 2026-12-30, at commit 9260413f2. Read to their end: the 21
  modules, the design patch, and the two sections "AR Runtime Surface" and "Nexus Descriptor And ACL Managers" of
  `../src_components.md`. Read in part: the callers (the places that grep found in Aether, Spellbook, Conduit, Rift
  and SpellCompiler), the names of the unit tests, the headings of the decisions index and single entries of it, and
  parts of the tickets that are named here (#504 whole). Some reasons come from the context docs and from the texts
  of the code, not from a ticket. Not read: the access rules (`acl/`), rooms and views (`rift/`) beyond single
  calls, the test bodies beyond a few, and the other canvases of Nexus. Where a line comes from a run, it says so.
  The runs were small scripts against a copy of the source at that commit. melder_design_eng then held points 1, 2, 3
  and 27 against the code by reading.
- **A reason** is a decision of the owner with its day, or the fault that something prevents. When nobody knows it
  any more, the sheet says so. A D-number stands in `../design/decisions/INDEX.md`. An epic or a task without a
  number is a file in `context_compass/tickets/`.
- **What looks odd** has a number that never changes, so that a ticket can name it.
- **The words:** a *world* is an AethericFrame. A *room* is a Rift with its space. A *managed world* is one that
  Nexus made itself. A *descriptor* is Nexus's copy of what a world holds. The *record* is what the Crystallizer keeps.
- **Against the overview** (`nexus.md`): its step 8 (rules change: every linked Rift is compiled anew) holds only while
  Nexus is active (1 here), and the refresh also reopens a gate that somebody else had closed (2).

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `Nexus` | The one root for rooms: policy, the list of rooms, and the way to everything below | 1 to 12 |
| `NexusFrameManager` | Makes and keeps the managed worlds | 13 to 17 |
| `NexusFrameBuilder` | Writes down, step by step, what a managed world shall be | 18 |
| `NexusFrameConfiguration` | What was written down for one managed world | 19 |
| `FrameDescriptorManager` | Keeps one descriptor per world, and writes what the core publishes into it | 20, 21 |
| `FrameACLManager` | Keeps the access rules of each world | 22, 23 |
| `NexusConfiguration` | The policy for the whole process | 24 to 28 |
| `NexusConfigurationBuilder` | Hands one such policy over to its caller | nothing |
| `RiftConfiguration` | The settings of one room | 29 |
| `NexusFrameMode` | How many managed worlds there are, and who gets which | nothing |
| `RiftAccessMode` | Three names for who may fetch a room | 30 |
| `RiftCreationMode` | Three names for who may make a room | 30 |
| `RiftSpaceType` | The kind of a room | 31 |
| `RiftValidationMode` | Three names for how strictly a room checks | 32 |
| `FrameDescriptor` | The descriptor of one world | 33 |
| `FrameRecord` | The published identity of a world | 34 |
| `FrameDescriptorPayload` | The published description of a world | 35 |
| `ConduitRecord` | The published identity of a conduit | nothing |
| `ConduitDescriptorPayload` | The published description of a conduit | nothing |
| `SpellRecord` | The published identity of a spell | 36 |
| `SpellDescriptorPayload` | The published description of a spell | 37 |

**New finds:** 1 to 7, 10 to 37. **With a ticket:** 8 (#284). **Decided:** none. **Stays like that:** none.
**Known before, without a ticket:** 9.

## The objects

### `Nexus`

- **What it does:** There is one for the process. It holds the policy, the list of rooms, the rules of each world,
  the descriptors and the managed worlds. It makes and ends rooms. It passes on what Spellbooks and conduits publish.
  When rules change, it gives the open rooms new ones.
- **Why it's like that:**
  - *A public root over a hidden Aether.* Aether owns the worlds, and Nexus owns the policy about them (D39 names the
    order in which the services are set up).
  - *Off until somebody switches it on.* `configure` or `activate` is needed before any room exists. Its text says
    that importing Melder shall not open anything. Publishing runs also while Nexus is off.
  - *Built once, under one lock.* A second thread could see a half-built Nexus (BUG-003, audit of 2026-07-17).
  - *The logger isn't swapped for itself.* Cleaning the old wrapper closed the sink of the new one (BUG-279).
  - *No new policy while it's active* (0.2.8210). A live Nexus reads its policy at every check of a room.
  - *A room is drained before it ends* (#274). A removal waits for the threads inside, and `cleanup` waits for all
    rooms under one shared time limit.
  - *One way out for a room* (0.2.8367, #495). Before, `Rift.cleanup` told nobody: its name stayed taken, and the
    next change of rules failed for every room on its worlds.
  - *Room budgets are reserved in one step* (BUG-055). Two rooms could both pass a limit of one.
  - *Ending Nexus on its own is allowed, and only its error says what to do* (the owner, 2026-12-28, #504).
- **Who relies on it:** Aether makes and ends it, and tells it when a world goes. Spellbook and Conduit publish into
  it. Rift asks it for policy, rules and worlds. The Crystallizer records it and loads it again. Users switch it on
  and make rooms. Agents reach it through their room.
- **How it ends:** Aether calls `cleanup` in `Aether().cleanup()`. It first drains every room, then ends the rooms,
  the installed policy, the room templates, the gate controller and the three managers, and the logger last. It only
  borrows Aether, the Crystallizer and, through its rooms, the worlds. Those are let go. A second call returns. A
  call of most methods afterwards raises that Nexus has been cleaned. A Spellbook that still holds the old Nexus gets
  an `AttributeError` when it publishes (#504, left like that).
- **What looks odd:**
  1. **Rules that change while Nexus is switched off never reach the open rooms.** Open a room, link its world, call
     `deactivate()`, deny the description of the world, call `activate()`. The room still shows it, all ten fields.
     Without the `deactivate()` it shows none. The refresh returns at once while Nexus is off
     (`nexus.py:3045`), and `activate` doesn't make up for it. A new room gets the new rules.
     *Run on 2026-12-30.*
  2. **A change of rules opens a gate that somebody had closed.** `disable_rift_gate(id)`, then any change of the
     rules of a world that the room has linked: the gate is open afterwards. The refresh closes the gates, and then
     opens every one that it closed, without looking at what it was before (`nexus.py:3074-3092`). A gate that a
     removal or `close_and_wait_rift` closed stays closed. What speaks for leaving it: a gate is mostly Nexus's own
     tool. *Run on 2026-12-30.*
  3. **A token that is required and was never set lets everybody in.** `creation_token_required=True` without a
     value: `create_rift()` without a token works. The same for `rift_access_token_required` and `get_rift`. Both
     compare the given token with the stored one, and both are `None` (`nexus.py:3466-3468`, `3492-3494`). The text
     of `with_creation_token_required` says that this leaves creation unreachable. *Run on 2026-12-30.*
  4. **`insert_head_frame_acl_configuration(..., select_as_current=False)` makes the rules current all the same.**
     The argument is never read. The text says that it's kept for old callers, and that "current/head separation is
     already implicit". *Run on 2026-12-30.*
  5. **Linking a managed world uses up the one target slot.** With the default policy, a room links the managed
     world, and then `default` or any other world: "Multiple target frames are disabled." The names of managed
     worlds skip the allow list, but they count against `max_target_frame_count`, for all rooms together. What speaks
     for leaving it: a linked world is a linked world. *Run on 2026-12-30, with a second world named `ops`.*
  6. **A policy that was replaced is never cleaned, and the installed one is cleaned although the caller made it.**
     `deactivate()`, then `activate(second)`: after `Aether().cleanup()`, `second` is cleaned and the first one
     isn't. Nothing says who ends a policy object. *Run on 2026-12-30.*
  7. **A failed batch of projections leaves the finished ones open.** `create_frame_projection_sets(["a", "b"])`,
     with `b` unknown: the set for `a` is built, the call raises, and nobody cleans it. The text calls the call "all
     or nothing". What speaks for leaving it: garbage collection takes it. *From reading.*
  8. **A change of rules from inside a room waits for its own ticket.** After the time limit it raises. The ticket
     is #284. *From reading.*
  9. **The limit for "active" rooms counts all registered rooms.** `max_active_rift_count=1`, one room that was
     never activated, and no second room can be made. The audit of 2026-07-17 found it (BUG-050), and no ticket
     carries it now. *From reading (`nexus.py:3731`).*
  10. **A room template can be cleaned while it is being copied.** `create_rift_configuration("x")` reads the
      template under the lock and copies it outside. A `register_rift_profile("x", ...)` on another thread cleans
      the old one in between. *From reading (`nexus.py:1073-1079`).*
  11. **Several texts describe something else.** `frame_manager`, `create_frame_projection_sets` and the getters of
      the rules say that the gate controller does their locking. The class has two "Threading" parts that differ.
      `create_configuration` says that `create_configuration` "remains as an alias". What speaks for leaving them:
      only texts. *From reading.*
  12. **`_get_required_target_frame_configuration` has no caller,** in the source and in the tests. *From reading.*

### `NexusFrameManager`

- **What it does:** Makes managed worlds, always with a first conduit, and returns that conduit. It knows which worlds
  are managed, which room may reach which, and removes them.
- **Why it's like that:**
  - *The world is built through `Spellbook` and `conjure`,* and the caller gets a conduit (D44, epic
    `refactor_nexus_frame_realization_into_spellbook_mediated_rooted_creation`). Before, it built a bare world first
    and returned the world.
  - *Creating a name that exists raises.* Fetching is a separate call (task
    `enforce_strict_nexus_create_vs_get_contract`).
  - *A name counts against the limit while it is being built.* Two threads could both pass a limit of one (BUG-051).
  - *No list of who is attached.* It asks the rooms and the mode each time. Its text says that a second list could
    go stale.
  - *It reads the list of rooms itself,* not `list_rift_ids()`, so that a room can end while Nexus is off (#495).
- **Who relies on it:** Nexus, for every managed world. Rift, through Nexus. Users, through `Nexus.frame_manager`.
- **How it ends:** Nexus cleans it, under its lock. It owns the written-down configurations and cleans them. It only
  borrows Nexus and the worlds, which Aether ends. A second call returns. A later call raises that it was cleaned.
  A world that ends early is dropped from it through `handle_aether_frame_disposal`.
- **What looks odd:**
  13. **The name of the first conduit is forgotten.** `create_nexus_frame(root_conduit_name="main")`, then a second
      root conduit in that world: `get_nexus_frame()` raises "has no root conduit named 'root'". The getter doesn't
      pass on the name, although the configuration holds it (`nexus.py:3203`, `nexus_frame_manager.py:1052-1096`).
      With one root it works, because the only one is taken. *Run on 2026-12-30.*
  14. **The numbered names don't skip taken ones.** In the mode `indexed`, create `aetheric_frame_system-1` by name,
      then one without a name: "already exists". The next try works. The number is also counted without the lock, so
      two rooms can get the same one (`nexus_frame_manager.py:520`, `805-810`). *The first part run on 2026-12-30, the
      second from reading.*
  15. **It hands out the world.** `Nexus().frame_manager.get_frame_for_rift(id)` returns the AethericFrame. D44 says
      that Nexus never does. What speaks for leaving it: the text of the facade calls it the way for advanced
      callers, and rooms get the conduit. *From reading.*
  16. **A managed world can't be removed while any room could reach it,** also one that never asked for it. In the
      modes `single` and `indexed`, one open room anywhere is enough for `remove` to raise "still in active Rift
      use". What speaks for leaving it: that is what "can still reach" means. *From reading.*
  17. **It waits for the wrong error.** `handle_aether_frame_disposal` catches `ValueError` when a descriptor is
      missing, and the lookup raises `KeyError` (`nexus_frame_manager.py:712-715`,
      `frame_descriptor_manager.py:690-694`). Today a managed world always has a descriptor. *From reading.*

### `NexusFrameBuilder`

- **What it does:** A chain of calls that collects the name, the protection flag, notes and the name of the first
  conduit of a managed world. `build()` gives the configuration, `create()` also makes the world.
- **Why it's like that:** Writing down and making are two steps, so that a caller can keep the configuration (its
  text). It only offers the one posture that the manager accepts: dynamic, AI-native and visible to rooms.
- **Who relies on it:** `NexusFrameManager.begin` makes it. Users who author a world.
- **How it ends:** It only borrows the manager, and holds plain values besides. Nobody in Melder calls `cleanup`; the
  caller may. A second call returns, a later call raises.
- **What looks odd:**
  18. **It does less than it says.** `dynamic_defaults()` sets what the constructor has set, and nothing can change
      it in between. The text says that the builder is mutable until `build()` or `create()`, but it stays usable
      after both. *From reading.*

### `NexusFrameConfiguration`

- **What it does:** Holds what was written down for one managed world, and turns it into the posture of the world and
  into a Spellbook configuration.
- **Why it's like that:** It refuses every posture but the one above, in its constructor and again in the manager.
  Its text says that it's kept so that somebody can compare what was asked with what exists.
- **Who relies on it:** The builder makes it, the manager realizes and keeps it, and reads `immutable` from it.
- **How it ends:** It holds plain values and a lock. The manager cleans it when its world goes, or with Nexus. A
  second call returns, a later read raises.
- **What looks odd:**
  19. **The manager takes over the caller's object, and nobody can read it back.** `create(configuration)`, then
      `Aether().cleanup()`: the caller's object is cleaned. The manager has no method that returns a configuration,
      so nobody can compare. The notes (`metadata`) are read by nothing. *The first part run on 2026-12-30, the rest
      from reading.*

### `FrameDescriptorManager`

- **What it does:** Keeps one descriptor per world. When a Spellbook or a conduit reports, it builds a record and puts
  it there, but only for a world that rooms may see.
- **Why it's like that:**
  - *Split off from Nexus,* which did two jobs (epic `frame_descriptor_manager_refactor`).
  - *The core pushes, nothing is polled.* A room can't link a world that has no descriptor.
  - *Lesser conduits are published, too* (epic `publish_lesser_conduits_into_nexus_descriptor`). A named one that
    goes back to its pool keeps its id and loses its name, so that rules that name the id don't dangle (2026-09-23).
- **Who relies on it:** Nexus, and through it the rules compiler, the views and the commands.
- **How it ends:** Nexus cleans it. It owns the descriptors and cleans them first. It borrows Aether and lets it go.
  A second call returns, a later call raises.
- **What looks odd:**
  20. **A descriptor stays after its world is gone.** `one_per_workspace`, three rooms that make a world each and are
      removed: no managed world and no rules are left, but three descriptors. They're emptied, and only dropped when
      Nexus ends. A process that makes many rooms grows by one each time. What speaks for leaving it: the same name
      can be published again. *Run on 2026-12-30.*
  21. **A failure to fetch the world is swallowed.** `_refresh_frame_posture_cache` catches every `Exception` around
      `_ensure_frame` and leaves the descriptor without its world, with no log
      (`frame_descriptor_manager.py:216-219`). The next report asks again only if the posture is missing, too.
      *From reading.*

### `FrameACLManager`

- **What it does:** Keeps one container of rules per world, and the reusable profiles. A change in a container calls
  back into Nexus, which refreshes the rooms.
- **Why it's like that:** Three families of rules per world, for viewing, commands and code, so that one can be wide
  while another is closed (its text). A world can have several sets (D45).
  Today every room reads `default` (#423, and #427 for the choice).
- **Who relies on it:** Nexus only. The rules compiler and the containers use its profile builder.
- **How it ends:** Nexus cleans it. It owns the containers, the profiles and the profile builder, and cleans them. It
  lets the callback go. A second call returns, a later call raises. When a world goes, its container is cleaned at
  once.
- **What looks odd:**
  22. **The version never changes.** `get_frame_acl_version()` is `"0.0.1"` before and after a change. Its text calls
      it a change marker to compare across time. The manager's own text says "placeholder". *Run on 2026-12-30.*
  23. **A registered profile can't be used for anything.** `register_frame_acl_profile` stores it, and Nexus can list,
      return and remove it. No rule, room or compiler reads that list. The text says that worlds can adopt such a
      profile by name. *From reading.*

### `NexusConfiguration`

- **What it does:** A list of 25 named settings with their types: who may make and fetch rooms, how managed worlds
  work, which worlds rooms may link, the limits, and the defaults of new rooms. It's frozen before use.
- **Why it's like that:**
  - *Process-wide,* because a limit that each room chose for itself could be passed by making another room (its
    text).
  - *Empty when new,* so that a load can say which settings it refused and which it filled in (its text).
  - *Frozen and activated are two marks,* as in the Crystallizer and MutationResearch configurations.
  - *A load seals without recording,* and `activate` records it later, because at load time nothing is on yet.
- **Who relies on it:** Nexus reads it at each check. The frame manager reads the mode, the name and the limit. The
  Crystallizer records it and loads it.
- **How it ends:** It holds values only, among them the two tokens. The installed one is cleaned by `Nexus.cleanup`.
  Any other is the caller's (see 6). A second call returns, a later call raises.
- **What looks odd:**
  24. **Five settings change nothing.** `auto_create_nexus_frames`, `allow_external_rift_registration`,
      `allow_nested_rift_creation`, `allow_target_frame_override` and `default_auto_create_space` are stored and
      checked, and nothing reads them. With `auto_create_nexus_frames=False`, a room still makes its world. The text
      of each setter says what it does. *The example run on 2026-12-30, the search from reading.*
  25. **A world can be allowed and denied at once.** `validate()` says that it checks this. Both lists with `"x"`
      freeze without a word; the deny wins at the check. *Run on 2026-12-30.*
  26. **Freezing a policy that was never installed replaces the recorded one.** With the record on and Nexus active
      with a limit of 5, `create_configuration().with_max_active_rift_count(99).finalize()` puts 99 into the record,
      as configured and enabled. The live Nexus still says 5. A load would bring back 99
      (`nexus_configuration.py:622-694`). *Run on 2026-12-30.*
  27. **The tokens go into the record as they are.** The text of `with_creation_token` says to treat the value as a
      secret and not to copy it. The record holds it in plain text (`nexus_configuration.py:672-676`). What speaks for
      leaving it: a load needs it. *Run on 2026-12-30. Not checked: a saved file.*
  28. **The texts speak of a lock that the writes don't take.** Every setter says that `set_property` serializes under
      the configuration lock. Neither `set_property` nor `freeze` takes it, here and in `RiftConfiguration`. What
      speaks for leaving it: a policy is mostly written by one thread. *From reading.*

### `NexusConfigurationBuilder`

- **What it does:** Holds one new `NexusConfiguration`, sets the defaults and the creation switch, and hands it over
  with `build()`, `finalize()` or `activate()`. Then the builder is used up.
- **Why it's like that:** Nexus was the only one of the four roots without a builder (its text). One owner at each
  step.
- **Who relies on it:** `Nexus.create_configuration_builder`, for users.
- **How it ends:** It owns the configuration until the handover, and cleans it only if it was never handed over. A
  second call returns, a later call raises.
- **What looks odd:** Nothing.

### `RiftConfiguration`

- **What it does:** The six settings of one room: its kind, the name of its space, whether it starts active, the
  checking mode, and two for printed output in a code room.
- **Why it's like that:** The settings of a room are kept apart from the room, so that nothing can change them through
  it (its text). It can be used for one room only. Printed output is returned to the agent, with a limit (#337).
- **Who relies on it:** Nexus builds and checks it. Rift and the room keep it and read it.
- **How it ends:** It holds values only. The room that took it cleans it. A template is Nexus's and is cleaned by
  Nexus. A second call returns, a later call raises.
- **What looks odd:**
  29. **Two threads can use the same one for two rooms.** `create_rift` looks whether it's used up before it takes
      the lock, and marks it inside (`nexus.py:1199-1222`). Both can pass. Then two rooms hold one object, and the
      first one to end cleans it under the other. *From reading.*

### `NexusFrameMode`

- **What it does:** `single`: one shared world. `indexed`: several, shared by name. `one_per_workspace`: one for
  each room, which only that room reaches.
- **Why it's like that:** It's process-wide, so that no room can choose a wider one (its text). A direct create is
  refused in `one_per_workspace`, because no room is named there.
- **Who relies on it:** `NexusConfiguration` stores it, `NexusFrameManager` decides by it.
- **How it ends:** It holds nothing to release.
- **What looks odd:** Nothing.

### `RiftAccessMode`

- **What it does:** Three names: `open`, `token_required`, `system_only`.
- **Why it's like that:** Nobody knows. Its text gives the idea of three steps of access.
- **Who relies on it:** Only tests that look at the enum itself. No code uses it.
- **How it ends:** It holds nothing to release.
- **What looks odd:**
  30. **This and `RiftCreationMode` are used by nothing.** Their texts say that they're stored in
      `NexusConfiguration`. That stores two flags and two tokens instead, and nothing gives `system_only` or
      `prebuilt_only`. *From reading.*

### `RiftCreationMode`

- **What it does:** Three names: `open`, `token_required`, `prebuilt_only`.
- **Why it's like that:** Nobody knows.
- **Who relies on it:** Only tests that look at the enum itself. No code uses it.
- **How it ends:** It holds nothing to release.
- **What looks odd:** See 30.

### `RiftSpaceType`

- **What it does:** The kind of a room: `static`, `capability` or `codegen`.
- **Why it's like that:** A room gets its kind once and has one space, so an agent can't switch to a wider kind (its
  text). What each kind may change is D52. The old word `dynamic` is still taken as `codegen` by both
  configurations.
- **Who relies on it:** Both configurations, Nexus's check of a world, and Rift, which builds the space by it.
- **How it ends:** It holds nothing to release.
- **What looks odd:**
  31. **Its members' text says that a code room has the same wide commands as a capability room.** The end of the
      same docstring says "slim manual surface", which is what the code room has. *From reading.*

### `RiftValidationMode`

- **What it does:** Three names: `strict`, `relaxed`, `unsafe`.
- **Why it's like that:** Nobody knows. Its text gives the idea.
- **Who relies on it:** Both configurations store it, and Nexus copies the default into a new room's settings.
  Nothing decides anything by it.
- **How it ends:** It holds nothing to release.
- **What looks odd:**
  32. **The checking mode of a room does nothing.** A room with `unsafe` checks like one with `strict`: no code
      reads the `validation_mode` of a room. The text also says that it's process-wide policy and
      not a room's choice, while `RiftConfiguration.with_validation_mode` sets it for one room. *From reading.*

### `FrameDescriptor`

- **What it does:** Holds what Nexus knows about one world: a reference to the world and its posture, the record of
  the world, the records of conduits and spells, and two indexes from owners to spells.
- **Why it's like that:** Rooms read the copy and don't walk the running world (its text). One lock keeps the records
  and indexes in step.
- **Who relies on it:** The descriptor manager writes it. The frame manager, the rules compiler and the views read it.
- **How it ends:** It owns the records and cleans them, when it's replaced, removed or cleaned. It only borrows the
  world and the posture. When a world goes, `clear_runtime_publication_state` empties it and keeps it (see 20).
- **What looks odd:**
  33. **Every read of a map is a copy of it.** A named lesser conduit that goes back to its pool makes a copy of all
      conduit records of its world, only to ask whether its id is in there
      (`frame_descriptor_manager.py:390`, `frame_descriptor.py:239-241`). The cost grows with the number of conduits.
      What speaks for leaving the copies: callers can't change the maps. *From reading. Not measured.*

### `FrameRecord`

- **What it does:** The identity of one published world: its name and id, a label and version of the format, the id
  of a Spellbook, and the payload.
- **Why it's like that:** Records hold what one can aim at, payloads hold the description, so that the description can
  change without the identity (its text; epic `nexus_record_contract_and_payload_type_alignment`).
- **Who relies on it:** The rules checker, which compares label and version, and the views.
- **How it ends:** Its descriptor owns it. It owns its payload and cleans it. A second call returns, a later read
  raises.
- **What looks odd:**
  34. **`config_origin_spellbook_id` is the Spellbook that published last.** Its text says that it's the one that set
      up the posture of the world. Each report of any Book, or of a conduit of it, writes the record again with that
      Book's id. A view shows the value. *From reading (`frame_descriptor_manager.py:328-333`).*

### `FrameDescriptorPayload`

- **What it does:** The description of a world: its posture, its root conduits with names, its named conduits and its
  clusters.
- **Why it's like that:** Values only, so that reading it never reaches into the running world (its text).
- **Who relies on it:** The record, the rules compiler and the views.
- **How it ends:** Its record cleans it. A second call returns.
- **What looks odd:**
  35. **It is put together in two places.** `NexusFrameManager._publish_frame_overview` and
      `FrameDescriptorManager._publish_frame_record` do the same walk over the world. Only the second one checks the
      version of the result. Both give the same fields today. *From reading.*

### `ConduitRecord`

- **What it does:** The identity of one published conduit: its id, the id of its root, its world, its Spellbook, and
  the payload.
- **Why it's like that:** See `FrameRecord`. A pooled conduit keeps its record without a name (2026-09-23).
- **Who relies on it:** The rules compiler, the views and the commands.
- **How it ends:** Its descriptor owns it, and it owns its payload. It goes when the conduit is removed, when a newer
  record replaces it, or with the world.
- **What looks odd:** Nothing.

### `ConduitDescriptorPayload`

- **What it does:** The description of a conduit: name, state, link policy, linked peers, parent and depth.
- **Why it's like that:** It carries values and ids, and no running object. It describes, and gives no right to do
  anything (its text).
- **Who relies on it:** The record, the rules compiler and the views.
- **How it ends:** Its record cleans it. A second call returns.
- **What looks odd:** Nothing.

### `SpellRecord`

- **What it does:** The identity of one published spell, kept under the pair of Spellbook id and spell id, with name,
  key, sharing rights, lifetime and the payload.
- **Why it's like that:** The pair keeps the same spell in two Books apart (its text). Views answer from the record
  and don't read the Spellbook.
- **Who relies on it:** The rules compiler, the views, the static room and the commands.
- **How it ends:** Its descriptor owns it, and it owns its payload. It goes when the spell is removed or replaced, or
  with the world.
- **What looks odd:**
  36. **It holds the user's class.** A class bound under a protocol: `record.spellframe` is that protocol itself, and
      not its name. So the descriptor keeps the class alive until the record goes. The other fields are values. What
      speaks for leaving it: rules and views match on it, and the record lets it go at its cleanup.
      *Run on 2026-12-30.*

### `SpellDescriptorPayload`

- **What it does:** The description of a spell: how it was bound, what it needs, what it's linked to, and whether it
  can be resolved. `from_spell_profile` builds it from the profile of the spell.
- **Why it's like that:** The binding part is copied field by field, without the bound object (its text). The
  relationships name targets by ids (2026-09-19, the story about the Nexus graph and history).
- **Who relies on it:** The record, the rules compiler and the views.
- **How it ends:** Its record cleans it. It empties its own maps. It lets the rest go without cleaning it.
- **What looks odd:**
  37. **One part is the spell's own live object.** `payload.resolution_payload` is the very
      `SpellResolutionProfile` of the spell, not a copy. It can be cleaned by the spell while the record still shows
      it. The text of the class says that payloads hold no running objects (`general_profile.py:154-164`,
      `spell_descriptor_payload.py:216`). *The identity run on 2026-12-30, the rest from reading.*

## The life of a managed world

| Call | What happens |
| --- | --- |
| `create_nexus_frame` on a room | The name is reserved. World and first conduit are made and published |
| `get_nexus_frame` | The first conduit is returned (see 13) |
| `create_frame_link` | The mode is checked, a target slot is counted (see 5), the room gets projections |
| The last room that reaches it ends | `single`, `one_per_workspace`: the world ends, unless protected |
| `frame_manager.remove` | Refused if protected, or while a room can reach it (see 16). Else the world ends |
| The world is ended from outside | Configuration cleaned, descriptor kept empty (see 20), rules removed |

A failed create takes back what it had made. In `indexed`, a world stays when its rooms end. A room that was linked
to a world isn't told when the world ends (#312).

## What the owner added

Nothing yet.

**Still to work out,** by the team:

- Nothing has been left open by the owner for this sheet. The one open question of Nexus stands at the end of
  `../design/src_architecture_design.md`, under "Open questions: Nexus".
