<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: Nexus room commands

**Signed off:** By the owner, 2026-12-31, by voice (#450): the sheet as it stood at commit 52f60a7fc.

The 5 modules and 5 classes of story #450 that are the command system, as they are today, at source 0.2.8393. A canvas
says what an object does, why it was built like that, who relies on it, and what looks odd. It changes nothing. What
the part has to do stands in its design patch until it's signed off and built: `component_design_patch_nexus.md`, in
`../patches/active/466_sort_the_design_docs/` and in `../patches/active/419_room_access_rules/`. The Rift, the room
and the workstation stand in [nexus_rooms_and_commands.md](nexus_rooms_and_commands.md).

- **Read by** a reading helper of melder_architect on 2026-12-30, at commit 705e86a9c (nothing under `src/melder/nexus`
  changed up to 6f7a9d3d2). Read to their end: the five modules of `nexus/rift/command_system/`, the room classes, the
  workstation, the gate, the command projection and the guide `docs/expert/agent-rooms.md`. Read in part: the Rift, the
  code engine, the rule compiler, Nexus's refresh and MutationResearch. Where a line comes from a run, it says so; the
  runs were throwaway scripts outside the repository. melder_architect then read the sheet the same day, compared
  its table with a room of each kind (88 commands, no difference) and saw 3, 5, 9, 12, 13, 16, 18 and 19 again.
- **A reason** is a decision of the owner with its day, or the fault that something prevents. When nobody knows it any
  more, the sheet says so. A D-number stands in `../design/decisions/INDEX.md`.
- **What looks odd** has a number that never changes, so that a ticket can name it.
- **The words:** a **world** is a frame. A **rule** here is an access rule, and **open** means that the rule allows
  commands to touch a thing. A **live** object is the object itself. A **definition** is the `Spell`, Melder's own
  object for a binding, not what it builds. **Data** is a copy: ids, text, numbers, dicts. **Code** is source text.

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `CommandSystem` | What every room can do, and the frame around each command | 1 to 9 |
| `StaticCommandSystem` | The static room's commands: they read, and use objects that exist | 10 to 13 |
| `CapabilityCommandSystem` | The capability room's commands: they also create, link and read research | 14 to 20 |
| `CodegenCommandSystem` | The codegen room's commands: they run code, and work on research | 21 to 24 |
| `CommandCatalog` | Reads each command's name, arguments and help from the code itself | nothing |

**New finds:** 3, 9, 12, 13, 16, 18, 20. **With a ticket:** 4 (#425), 5 (#590), 17 (#428, #419), 19 (#323),
21 (#311). **Decided:** none. **Stays like that:** none. **Known before, without a ticket:** 2, 8, 24.
**Kept out until it's repaired:** 1, 6, 7, 10, 11, 14, 15, 22, 23.

## The objects

### `CommandSystem`

- **What it does:** the base of the three command classes. It holds 15 shared commands, the two help commands, the two
  DevOps commands, the rule questions, and the frame around a command (gate, hooks, lock, memory). Every room's object
  also has `list_supported_command_methods`, `run_command` and `tool_definitions`, which stand in no command list.
- **Why it's like that:**
  - *A rule is asked before an object is handed out* (the class's own text). Asked after, the object has already left.
  - *Commands don't keep results* (the class's own text). Else every read would silently keep objects alive.
  - *The ticket is taken first and given back last* (#274, 2026-11-09). A removal or a change of rules waits for the
    command instead of tearing the room down under its hooks and its record.
  - *The target commands take no lock* (#274, 2026-11-09). Agents of one room waited or froze on each other's code.
  - *Help and calls by name are read from the code* (#339, 2026-11-22). A wrong call used to raise Python's
    `TypeError`, and there was no help. Nothing kept by hand can fall behind.
  - *A spell id gets exactly the version that it names* (since 0.2.8253). It used to get the active version.
- **Who relies on it:** the three room kinds, each of which builds its own subclass; agents and harnesses, through
  `rift.space.command_system`; the guide on agent rooms.
- **How it ends:**
  - *Holds:* its id and the room's id (text), its lock, the Rift, the room, the workstation, and the room's DevOps
    system where there is one.
  - *Owns:* the lock and the two ids. *Borrows:* everything else.
  - *Ended by:* the room, in `RiftSpace.cleanup`, when the Rift ends and its gate has drained.
  - *Order:* the Rift cleans its room before its gate and compiled rules. In the room, the code engine and the DevOps
    system go first, where there are such; then the viewer, this command system, the workstation, events and memory.
  - *Inside:* under its lock it marks itself cleaned and deletes its fields, then the lock. It cleans nothing borrowed.
  - *A later call* raises `RuntimeError` ("has already been cleaned"). A second cleanup does nothing.
- **What looks odd:**
  1. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  2. **Each command asks for itself**, in a shared helper or in its own lines, and nothing makes a new command ask.
     What speaks for leaving it: each question stands where the work is, and helpers cover most commands. *From
     reading.*
  3. **The check for handing out raw objects refuses nothing** (`command_system.py:1886-1921`). It refuses only names
     in a class set, which is empty, and no class sets it. It reads like a gate. What speaks for leaving it: it costs
     one set lookup, and gives a room kind a place to deny getters. *From reading.*
  4. **The target commands ask no rule**, and not the member rules either. Under `safe`, which denies calling a method,
     `execute_target_method` still calls one. What speaks for leaving it: the room holds what it was given, and the
     guide treats use after a grant as another boundary. *Run on 2026-12-30.* (#425)
  5. **A spell can't be closed to commands with the ready-made profiles:** `deny_spell_enable` is refused. What speaks
     for leaving it: a set that closes spells and still allows member actions contradicts itself. *Run on 2026-12-30.*
     (#590)
  6. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  7. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  8. **`get_nexus_frame` and `link_frame` ask no command rule.** They go by Nexus's own list and policy. What speaks for
     leaving it: a Nexus world is made for rooms, and linking is how a room gets a world at all. *Run on 2026-12-30.*
  9. **Memory keeps less, and at times something else, than what happened.** A command that raises leaves no record
     (the code commands do record). In a room on two worlds, a command that takes no world (target, research, help)
     leaves none ([nexus_rooms_and_commands.md](nexus_rooms_and_commands.md), 29). `materialize_codegen` records
     `accepted: True` also when the name was refused or the module raised: the record is the validation's. What speaks
     for leaving it: a record says that an action happened, and the caller gets the refusal itself. *Run on
     2026-12-30.*

### `StaticCommandSystem`

- **What it does:** adds `meld_existing_spell` and three status commands, and turns the three spell getters into "the
  live object, when there is one". Those getters build nothing. A spell that keeps no single object (`many`, one for
  each spellspace, a managed quantity) is refused.
- **Why it's like that:**
  - *A static room uses the objects that exist and creates none* (the owner, D52, 2026-12-24).
  - *What it may not do, it doesn't have* (the class's own text). Creating and linking stand on the capability class,
    so the room's list names no command that could only refuse.
  - *Three kinds of spell are refused* (the managed one since 2026-10-15): there's no one object to hand out.
- **Who relies on it:** static rooms, for agents that should change less (D52).
- **How it ends:**
  - *Holds, owns, borrows:* what the base class does; it adds no field.
  - *Ended by:* its room, at the Rift's end: the viewer first, then this, then workstation, events and memory.
  - *A later call* raises `RuntimeError`. A second cleanup does nothing.
- **What looks odd:**
  10. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  11. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  12. **The object has more than the list.** It also has the two `devops_` commands, which raise, and three
      `get_conduit_*` methods that exist only to raise `AttributeError`, though the class's text says that such methods
      aren't there. What speaks for leaving it: a call by name keeps to the list, and the stubs name what's missing.
      *Run on 2026-12-30.*
  13. **A source id without a colon gets Python's own message** ("not enough values to unpack") from
      `describe_spell_status_by_source_id`, where `get_spell_by_source_id` says how the id has to look. What speaks for
      leaving it: only a caller's own mistake gets there. *Run on 2026-12-30.*

### `CapabilityCommandSystem`

- **What it does:** adds 29 commands for conduits, links, clusters and melding, and 21 research reads, and lists the
  two DevOps commands: 69 commands with the shared ones.
- **Why it's like that:**
  - *`meld` is what sets it apart from static* (the class's own text): it builds, so this room takes on lifetimes.
  - *Research is read only here* (the class's own text): what takes code or organises the record is for codegen.
  - *DevOps stands here and in codegen* (#380, 2026-12-17), where notches happen.
  - *Deeper work stays on the conduit object* (the room's own text), not copied method by method into commands.
- **Who relies on it:** capability rooms.
- **How it ends:**
  - *Holds, owns, borrows:* what the base class does; it adds no field. The room owns the DevOps system.
  - *Ended by:* its room. `CapabilityRiftSpace.cleanup` cleans the DevOps system first, then the base room ends this
    command system after the viewer.
  - *A later call* raises `RuntimeError`. A second cleanup does nothing.
- **What looks odd:**
  14. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  15. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  16. **The cluster commands don't tie the cluster to the conduit named.** They ask whether that conduit is open, and
      then act on the world's clusters: a cluster made through one conduit was deleted through another.
      `create_cluster` can't ask for a cluster that shares everything, which the conduit cloud can. What speaks for
      leaving it: clusters belong to the world. *Run on 2026-12-30; the sharing cluster from reading.*
  17. **The research commands ask no rule.** They read what research holds, which is every world of the process. What
      speaks for leaving it: research is one record for the process, and a world carries no mutation record of its
      own. *Run on 2026-12-30.* (#428, #419)
  18. **`research_diff` of two groups fails in a capability room.** Its default strategy is "structural", which groups
      don't have: `KeyError`. The codegen room picks "members" for two groups. What speaks for leaving it: naming
      `strategy="members"` works. *Run on 2026-12-30.*
  19. **Code of the application or the agent runs under the command lock.** `meld` runs constructors there, and
      `materialize_codegen` runs the new module there: another command of the room waited 1.5 s behind a sleep of
      1.5 s in each. What speaks for leaving it: the lock keeps the name check and the publish of a module in order.
      *Run on 2026-12-30.* (#323)
  20. **Two classes hold the same methods.** 12 conduit helpers and the 21 research reads are written out in the
      capability class and again in the codegen class; `research_diff` has drifted apart (18). What speaks for leaving
      it: each room's commands can be read in one file. *From reading.*

### `CodegenCommandSystem`

- **What it does:** the front of the room's code engine, plus 12 conduit helpers, 4 shared spell lookups, the target
  commands and 34 research commands: 62 with the rest. Its list has no `meld` and no `link`.
- **Why it's like that:**
  - *A thin front over one engine* (the class's own text): checking and running code has one owner.
  - *A record holds the whole source* (the class's own text): for written code, the source is the record.
  - *Fewer manual helpers than a capability room* (the room's own text). Why each one was left out isn't written down.
  - *A new module name must be free* (the owner, 2026-10-25): no loaded, Melder, standard or installed name.
- **Who relies on it:** codegen rooms, and the code that runs in them, which holds this object as `command`.
- **How it ends:**
  - *Holds:* the base class's fields and the room's `CodegenSystem`. *Borrows* that engine; the room owns it.
  - *Ended by:* its room. `CodegenRiftSpace.cleanup` cleans the engine, then the DevOps system, then the base room
    ends this command system after the viewer.
  - *Inside:* it sets its engine field to `None`, and doesn't delete it, then runs the base cleanup.
  - *A later call* raises `RuntimeError`. A second cleanup does nothing.
- **What looks odd:**
  21. **A world name that the room doesn't know runs, too.** `execute_codegen(code, frame_name="nowhere")` is
      accepted, under the safe posture. What speaks for leaving it: that posture takes no imports and denies the safe
      list of builtins. *Run on 2026-12-30.* (#311)
  22. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  23. **Kept out of this sheet until it's repaired.** The number stays, so that the others don't move.
  24. **One unreadable installed package stops every new module name.** The name check reads the files of every
      installed package, each time. What speaks for leaving it: it guards a name that an installed package owns. *From
      reading,* and a note of 2026-12-29 on #428, whose author ran it.

### `CommandCatalog`

- **What it does:** static methods that turn a command's signature and docstring into the rows of `describe_commands`,
  the help of `describe_command`, the check and refusals of `run_command`, and the `{name, description, input_schema}`
  of `tool_definitions`. For example, `run_command("link_frame", {})` answers `accepted: False`, with
  `missing_arguments: ("frame_name",)` and the signature.
- **Why it's like that:**
  - *Nothing is kept by hand* (#339, 2026-11-22), so help can't drift from the code.
  - *Annotations are read, not evaluated:* some types are imported for type checking only.
  - *Arguments go by name only.* So through `run_command` a target method gets no positional arguments. An argument
    typed `object`, such as `meld`'s `spell`, has no JSON type in its schema, only a text.
- **Who relies on it:** the four help and call methods of the command classes; harnesses that offer commands as tools.
- **How it ends:** it holds, owns and borrows nothing. It's never made, so nobody ends it, and no call can come too
  late.
- **What looks odd:** nothing found.

## The life of one command

| Step | What happens |
| --- | --- |
| 1 | The command system has to be live, or the call raises |
| 2 | A ticket at the Rift's gate, one for each thread; a command inside another of the same Rift passes |
| 3 | Pre-hooks of the category, then of the name; not again for a command inside another one |
| 4 | The command lock, one for each room |
| 5 | The world's name is settled, the rules are asked, the work is done |
| 6 | The lock is let go |
| 7 | A memory record, when the command returned, someone listens and a world can be named (9) |
| 8 | Post-hooks, then the ticket is given back |

A closed rule raises `ValueError` ("Command access ... is disabled"). A closed gate, a missing code engine, a missing
DevOps system or research that isn't activated raise `RuntimeError`.

| Command | What differs |
| --- | --- |
| The three target commands | No command lock |
| `execute_codegen` | The lock only to find the world and the engine; the script runs outside it |
| `execute_codegen` | Category "codegen". Refused and failed runs are recorded too |
| `validate_codegen` | Category "codegen" |
| `materialize_codegen` | Category "codegen". All of it runs under the lock, the module's code too (19) |
| `devops_validate_pending` | The rules are asked under the lock; the checks run after it |
| `research_preview` | With a world, it first runs `validate_codegen` as a command of its own |
| `run_command` | No ticket and no lock of its own; a wrong call comes back as a dict |
| `tool_definitions` | No ticket, no hook, no record |

## When two threads or a change of rules cross a call

- **Two commands of one room** take turns on the command lock. The target commands and a running script don't take it,
  so they run beside others.
- **A change of rules while a command is inside** waits for it at the gate, then swaps the compiled rules. So the
  command runs on the old rules to its end. *From reading.*
- **A command that starts while the change waits** waits too, and runs on the new rules. *Run on 2026-12-30.*
- **A command that stays inside longer than the gate's timeout** (30 s unless set): the change is committed, the commit
  raises, no open room is refreshed, and the error says so. *Run on 2026-12-30.*
- **With `projection_refresh_gate_enabled` off** the change doesn't wait. A command that's reading the old rules can
  fail, because they're cleaned under it. *From reading.*
- **A world that changes beside a command:** the records are read from a copy taken in one step
  (`frame_descriptor.py:226-258`). What a command hands out is borrowed: a conduit that ends later raises when it's
  used. *From reading.*
- **A conduit made after the rules were compiled** is refused by id until the room's rules are built again
  ([nexus_rooms_and_commands.md](nexus_rooms_and_commands.md), 12).
- **A removal of the Rift** refuses new commands and waits for those inside. A command that removes its own Rift isn't
  waited for, and leaves no memory record. *From reading.*
- **Research from two rooms** goes into one record for the process, under the record's own locks. *From reading.*
- **A script and a second agent's `validate_codegen`** can stop each other for good, over the command lock and the
  engine's lock ([nexus_room_code.md](nexus_room_code.md), 3).

## Every command of every room kind

A room of each kind was opened and asked with `list_supported_command_methods()`: **static 21, capability 69,
codegen 62, together 88 different commands.** *Run on 2026-12-30.*

What they ask was tried too: each command of each room was called with everything open, and again with each of the
world, conduit and spell rules closed. To close the spell rule, the run registered a profile with no member rules,
because of 5. *Run on 2026-12-30.*

| Of the commands | Static | Capability | Codegen | Of the 88 |
| --- | --- | --- | --- | --- |
| Ask a command rule | 14 | 41 | 18 | 44 |
| Go by the codegen rules instead | 0 | 0 | 3 | 3 |
| Ask no access rule | 7 | 28 | 41 | 41 |

**The columns.** *Rooms:* S static, C capability, X codegen. *Takes:* **world** is an optional `frame_name`; left
out, it's the room's one linked world, and a room on two worlds has to name it. *Asks:* the command rules that the call
goes by; **kept out** where the answer is part of a find that isn't repaired. *Where:* **command** (in the command's
own lines), **helper** (in a shared method that the command calls), **none**. A number in brackets is a find above.

### Worlds and code

| Command | Rooms | Takes | Hands back | Asks | Where |
| --- | --- | --- | --- | --- | --- |
| `link_frame` | S C X | a world's name | nothing | none; Nexus's own list (8) | Nexus |
| `get_nexus_frame` | S C X | world | live root conduit | none; Nexus's own policy (8) | Nexus |
| `validate_codegen` | X | code, world | data | codegen rules (21) | code validator |
| `execute_codegen` | X | code, world | data; `result`: any object | codegen rules (21) | code validator |
| `materialize_codegen` | X | code, module, world | data; a module | codegen rules, name check | validator, command |

### Conduits

| Command | Rooms | Takes | Hands back | Asks | Where |
| --- | --- | --- | --- | --- | --- |
| `get_conduit_cloud` | C X | world | live conduit cloud | kept out | command |
| `get_conduit_by_id` | C X | world, conduit id | live conduit | world, conduit | helper |
| `get_conduit_by_name` | C X | world, conduit name | live conduit | world, conduit | helper |
| `list_conduit_ids` | C X | world | data | world; closed: left out | helper |
| `list_conduit_names` | C X | world | data | world; closed: left out | helper |
| `count_conduits` | C X | world | data | world; closed: not counted | helper |
| `has_conduit_id` | C | world, conduit id | yes or no | world; closed: "no" | helper |
| `has_conduit_name` | C | world, conduit name | yes or no | world; closed: "no" | helper |
| `find_conduit_id_by_name` | C X | world, conduit name | id, or `None` if closed | world, conduit | command |
| `create_lesser_conduit` | C | world, conduit, name | live conduit | world, conduit | helper |
| `link` | C | world, two conduits | yes or no | world, both conduits | helper |
| `sever_link` | C | world, two conduits | yes or no | world, both conduits | helper |
| `create_cluster` | C | world, conduit, cluster | nothing | world, conduit (16) | helper |
| `delete_cluster` | C | world, conduit, cluster | nothing | world, conduit (16) | helper |
| `join_cluster` | C | world, conduit, cluster | nothing | world, conduit | helper |
| `leave_cluster` | C | world, conduit, cluster | nothing | world, conduit | helper |
| `list_clusters` | C X | world, conduit | data | world, conduit | helper |
| `get_links` | C X | world, conduit | live conduits | world, conduit | helper |
| `get_lesser_conduit` | C | world, parent, child id | live conduit or `None` | world, conduit | helper |
| `get_initiated_conduit` | C | world, conduit, peer id | live conduit or `None` | world, conduit | helper |
| `get_provider_conduit` | C | world, conduit, peer id | live conduit or `None` | world, conduit | helper |
| `get_initiated_conduits` | C | world, conduit | live conduits | world, conduit | helper |
| `get_provider_conduits` | C | world, conduit | live conduits | world, conduit | helper |
| `get_contracted_conduits` | C X | world, conduit | live conduits or `None` | world, conduit | helper |
| `get_spell_in_contracts` | C X | world, conduit, spell id | definition or `None` | world, conduit | helper |
| `get_spells_in_contract_by_conduit` | C | world, conduit, peer id | definitions or `None` | world, conduit | helper |
| `get_spells_in_contract_by_conduit_name` | C X | world, conduit, peer name | definitions | world, conduit | helper |
| `get_resolution_state` | S C | world, conduit | live state object | world, conduit | helper |
| `get_active_spellspace` | S C | world, conduit | live spellspace or `None` | world, conduit | helper |
| `snapshot_state` | S C | world, conduit | data | world, conduit | helper |
| `devops_list_incidents` | C X | world, conduit, status | data (incident copies) | world, conduit | helper |
| `devops_validate_pending` | C X | world, conduit, spell ids | ids; runs owed checks | world, conduit | helper |

### Spells

In the column "Hands back", S is a static room and C a capability room.

| Command | Rooms | Takes | Hands back | Asks | Where |
| --- | --- | --- | --- | --- | --- |
| `describe_spells_in_conduit` | S C X | world, conduit | data | world, conduit | helper |
| `find_spell_id` | S C X | world, conduit, spell's names | id | world, conduit | helper |
| `find_spell_key` | S C X | world, conduit, spell's names | key | world, conduit | helper |
| `get_spell_permissions` | S C X | world, conduit, spell id | text | world, conduit | helper |
| `get_spell_by_source_id` | S C | world, source id | S: live object; C: definition | kept out | command or helper |
| `get_spell_by_index_id` | S C | world, index id | S: live object; C: definition | kept out | helper |
| `get_spell_by_spell_id` | S C | world, spell id | S: live object; C: definition | kept out | command |
| `meld_existing_spell` | S C | world, conduit, spell | live object that exists | world, conduit | helper |
| `meld` | C | world, conduit, spell, override | live object; builds it | world, conduit | helper |
| `describe_spell_status_by_source_id` | S | world, source id | data (13) | kept out | helper |
| `describe_spell_status_by_id` | S | world, spell id | data | kept out | helper |
| `describe_spell_status_by_index_id` | S | world, index id | data | kept out | helper |

### The target, and help

| Command | Rooms | Takes | Hands back | Asks | Where |
| --- | --- | --- | --- | --- | --- |
| `get_target_attribute` | S C X | member name | what the attribute holds | none (4) | none |
| `get_target_method` | S C X | member name | a bound method | none (4) | none |
| `execute_target_method` | S C X | member, arguments, result name | what the method returns | none (4) | none |
| `describe_commands` | S C X | nothing | data | none | none |
| `describe_command` | S C X | command name | data | none | none |

### Research

None of them takes a world, and none asks a rule (17). *Where* is "none" for all 34.

| Command | Rooms | Takes | Hands back | Asks |
| --- | --- | --- | --- | --- |
| `research_walk` | C X | lane | data | none |
| `research_history` | C X | spell id | data | none |
| `research_heads` | C X | nothing | data | none |
| `research_residency` | C X | spell id | data: where the version is now | none |
| `research_campaign_view` | C X | campaign | data | none |
| `research_recent` | C X | how many | data | none |
| `research_diff` | C X | two ids, strategy | a diff; code with some strategies (18) | none |
| `research_source` | C X | spell id, module | code | none |
| `research_module` | C X | spell id, module | code and data | none |
| `research_part` | C X | spell id, part name | code | none |
| `research_parts` | C X | spell id | code | none |
| `research_part_diff` | C X | two ids, part name | code | none |
| `research_module_graph` | C X | spell id | data | none |
| `research_source_drift` | C X | nothing | data | none |
| `research_impact` | C X | spell id or module | data | none |
| `research_group_view` | C X | group id | data | none |
| `research_group_diff` | C X | two group ids | data | none |
| `research_group_impact` | C X | group id | data | none |
| `research_group_footprint` | C X | group id | data | none |
| `research_group_drift` | C X | group id | data | none |
| `research_group_history` | C X | group id, campaign | data | none |
| `research_preview` | X | code, version, module, world | data and a diff | none |
| `research_synthesize` | X | two ids, names to take | code | none |
| `research_create_lane` | X | lane name | data; writes | none |
| `research_attach` | X | lane, target lane, spell id | nothing; writes | none |
| `research_detach` | X | lane | nothing; writes | none |
| `research_join` | X | lane, receiving lane | data; writes | none |
| `research_archive` | X | lane | nothing; writes | none |
| `research_set_campaign` | X | campaign | nothing; writes | none |
| `research_clear_campaign` | X | nothing | nothing; writes | none |
| `research_stage_ancestry` | X | spell ids | nothing; writes | none |
| `research_clear_staged_ancestry` | X | nothing | nothing; writes | none |
| `research_group_register` | X | spell ids | data; writes | none |
| `research_group_recompose` | X | group id, ids in and out | data; writes | none |

## The target commands and the workstation

The **target** is one binding on the room's workstation, picked with `set_target`. The agents of a room share it. The
three target commands read an attribute of it, hand out a method of it, or call one.

| They check | They don't check |
| --- | --- |
| The Rift's gate lets the agent in | Whether the world, the conduit or the spell is open to commands |
| A member name was given | The member rules: call, read, write, dunder (4) |
| A target is picked, and its binding still exists | Where the object came from, or whether that still exists |
| For a method, that the attribute can be called | The member name: `__call__` and other dunder names pass |

- They take no command lock: reading an attribute may run a property, and calling a method runs other code (#274).
- A result is kept only when `execute_target_method` gets `bind_as_name`, in the objects, attributes or methods store.
- What the room holds stays usable after its world or conduit is closed. The guide says that a bound object keeps its
  ordinary behaviour.
- The workstation's own `call_target` and `cleanup_target` aren't commands. They take the gate ticket, belong to no
  hook category and leave no memory record. *From reading.*

## The research commands in plain words

**Where the data comes from.** None of it belongs to a room or a world.

- **The research record** (`MutationResearch`, one for the process): lanes, which are named lines of versions; a
  journal; groups; campaigns. While it isn't activated, every research command raises.
- **The crystallizer's record:** the modules and code recorded for each version. Source, diffs, graphs and impact need
  it activated. A source read takes the recorded text first, and else the file on disk.
- **The running worlds:** `research_residency` looks in the live Spellbooks for where a version is now.

**What they tell.**

- **History:** `research_history` (what's known of one version), `research_walk` (a lane's versions in order),
  `research_heads` (each lane's newest), `research_recent` (the latest events), `research_campaign_view` (what one
  campaign recorded), `research_residency` (where a version is now).
- **Source:** `research_source`, `research_module`, `research_part` and `research_parts` give the code of a version's
  modules, of one module, of one class or function, or of all of them. `research_module_graph` shows how the modules
  depend on each other, `research_source_drift` which files changed since they were recorded.
- **Diff:** `research_diff` and `research_part_diff` show what differs between two versions: the shapes ("structural",
  the default for two spells), the text ("source"), or each class and function ("parts").
- **Impact:** `research_impact` shows what else a change of a spell or a module would touch.
- **Group:** a group is a named set of versions, for information only. `research_group_register` and
  `research_group_recompose` make and change one. `research_group_view`, `research_group_diff`,
  `research_group_impact`, `research_group_footprint`, `research_group_drift` and `research_group_history` ask about it.
- **Preview:** `research_preview` takes code and runs none of it. It tells what the code defines and imports, how it
  differs from the version that it would replace, and what that would touch. `research_synthesize` puts parts of two
  recorded versions into a new source text.
- **Organising:** `research_create_lane`, `research_attach`, `research_detach`, `research_join`, `research_archive`,
  `research_set_campaign`, `research_clear_campaign`, `research_stage_ancestry` and `research_clear_staged_ancestry`
  write to the record.

## What the owner added

1. On 2026-12-30: the commands are a command pattern, a set of actions that a room offers and the rules open or close
   (#428).
2. On 2026-12-30: the outcome of the rules is to be worked out once, as a layer, so that no command applies rules
   itself (#428).

**Neither is built,** and no design of them is signed off. A draft stands in
`../patches/active/428_nexus_architecture/sdd_nexus.md`. No D-number yet.

**Still to work out,** by the team:

- Whether the commands become objects of their own, or stay methods on the command classes (#428).
- Whether what the view rules hide is also closed to commands (#428, #590).
- Whether an object that a room already holds is checked again when the rules change (#428).
- Whether `meld` and `materialize_codegen` may stop holding the command lock (#323).
