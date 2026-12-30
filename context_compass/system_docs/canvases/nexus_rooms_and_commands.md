<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: Nexus rooms and commands

**Signed off:** Not yet. This is a draft.

The Rift, its room, the commands and the workstation of story #450, as they are today, at source 0.2.8393. A canvas
changes nothing.

- **Read by** melder_architect on 2026-12-30, at commit 9260413f2: the linking of a world to a Rift, the building of
  its compiled rules, the room's wiring, the command classes' lists and gate calls, and the command lists (run). The
  gate, the projections' cleanup, hooks, events and memory come from the context docs. The workstation was read only
  where named below.
- **The words:** a **room** is a Rift's working space. **Fetching** is a command that hands back something of a
  world. The **target** is the object on the workstation that the target commands work with.

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `Rift` | One agent's way in: linked to worlds, owns one room, holds each world's compiled rules | |
| `FrameLinkContract` | For one linked world, which named set of each kind of rules is read ("default") | |
| Projection set | One world's compiled rules for this Rift: one for views, one for commands, one for room code | |
| `RiftGate` | Counts who is inside, so a change or a removal can wait | |
| `RiftSpace` | The room: viewer, commands, workstation, events, memory | |
| `StaticRiftSpace` | A room whose commands reuse and read | |
| `CapabilityRiftSpace` | A room that also creates and links, with a DevOps system | |
| `CodegenRiftSpace` | A room that also runs code, with a DevOps system | |
| `CommandSystem` | What every room can do, and the gate around each command | 1, 2, 6 |
| `StaticCommandSystem` | The static room's commands | |
| `CapabilityCommandSystem` | The capability room's commands | 3, 4 |
| `CodegenCommandSystem` | The codegen room's commands | 3, 4 |
| `CommandCatalog` | Reads each command's name, arguments and help from the code, and runs one by name | |
| `Workstation` | Named objects, attributes and methods that the room holds; one of them is the target | 5 |

## Linking a world

1. The world must allow it: it was configured with `rift_enabled`, and a codegen room also needs a dynamic,
   AI-native world.
2. Its name must be one that Nexus may reach, and the budget of linked worlds must have room.
3. The world's current rules are checked against its records.
4. The Rift reserves the world, makes its link contract, and compiles the three projections.

## The commands of each kind (run)

- **Every room:** `link_frame`, `get_nexus_frame`, `get_target_attribute`, `get_target_method`,
  `execute_target_method`, `describe_spells_in_conduit`, `find_spell_id`, `find_spell_key`, `get_spell_permissions`,
  `describe_commands`, `describe_command`.
- **Static (21):** also `get_spell_by_spell_id`, `_by_source_id`, `_by_index_id`, three status reads,
  `meld_existing_spell`, `get_resolution_state`, `get_active_spellspace`, `snapshot_state`.
- **Capability (69):** also the conduit lookups and lists, `meld`, `meld_existing_spell`, `link`, `sever_link`,
  lesser conduits, clusters, DevOps, and 21 research reads.
- **Codegen (62):** also conduit lookups and lists, `validate_codegen`, `execute_codegen`, `materialize_codegen`,
  DevOps, and 34 research commands. No `meld` and no `link`.

A room that may not do something doesn't have the command; it isn't refused at call time.

## The life of one command

| Step | What happens |
| --- | --- |
| 1 | The command takes a ticket at the Rift's gate, then runs the room's hooks |
| 2 | A command that fetches asks the compiled command rules: the world, the conduit, the spell |
| 3 | It does its work, mostly under the command system's lock |
| 4 | A result can be bound to the workstation by name |
| 5 | A memory record is kept, hooks run, the ticket is given back |

The target commands (`get_target_attribute`, `get_target_method`, `execute_target_method`) take no lock and ask no
rule: they work on what the room already holds. A spell fetched in a capability room is the spell's definition;
`meld` gives the live object. *Run.*

## The workstation

One for each room, shared by the room's agents (the owner, 2026-11-08). It never makes objects. A static room's
holds them weakly by default, the others strongly. It doesn't clean the objects it holds; `cleanup_target` runs the
target's own cleanup methods on request.

## How it ends

Nexus removes a Rift, or `rift.cleanup()` does (D79): the gate drains, then the Rift cleans its room, gate, link
contracts and compiled rules. The room cleans its viewer, commands, workstation, events, memory, and its codegen and
DevOps system where it has one (D57, D64). It only borrows Nexus and the world's objects, except where Nexus made the
world for its rooms.

## What looks odd

1. **The member rules aren't asked by the target commands**, so what a profile denies on a member is done all the
   same. *Run.* (#425)
2. **Each command asks for itself,** in helpers. Nothing makes a new command ask. *From reading.*
3. **The research commands ask no rule.** They read what research holds, which is every world of the process. *By
   melder_1's reading.* (#428)
4. **A capability room's live door isn't bound** by the room's rules once melded through. Agreed (#419).
5. **What the workstation holds stays usable** after its world or conduit is closed. *Run.* The context docs state
   it as intended.
6. **`link_frame` asks no access rule,** only the world's own settings and Nexus's list. *From reading.* In a static
   room, `get_nexus_frame` hands out a live root conduit with no command rule asked. *By melder_1's reading.* (#428)

## What the owner added

On 2026-12-30: the commands are a command pattern, a set of actions that a room offers and the rules open or close.
The rules' outcome should be worked out once, as a layer over the runtime, so that no command applies them itself.

**Still to work out,** by the team:

- Whether the commands become objects of their own, or stay methods on the room's command classes.
- Whether an object that the room holds is checked again when the rules change.
