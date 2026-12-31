<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: Nexus, the whole

**Signed off:** By the owner, 2026-12-31, by voice (#428): the sheet as it stood at commit 52f60a7fc.

How the parts of Nexus fit together, as they are today, at source 0.2.8393. Each part has, or gets, a sheet of its
own under epic #430: core and publishing (#448), access rules (#449), rooms and commands (#450), views (#451),
room code (#452). A canvas changes nothing.

- **Read by** melder_architect on 2026-12-30, at commit 9260413f2: the wiring of a Rift and its room, the building of
  a room's compiled rules, the rule store, the command gates, and the command lists (run). The views and the code of a
  codegen room weren't read to their end; what's said of them comes from the context docs. melder_1's rooms branch
  isn't part of this: it isn't shipped. melder_design_eng's sheets on publishing, views and room code read those
  parts to their end.
- **The words:** a **world** is a frame. A **room** is what an agent works in. A **rule** here is an access rule
  (ACL); a **link** between conduits is something else than a Rift being linked to a world.

## In one look

| Part | In one sentence | Sheet |
| --- | --- | --- |
| Nexus | The one entry point: its configuration, the Rifts, the worlds it may show, the rules of each world | #448 |
| World descriptors | What each world publishes about itself: its conduits and spells as records, not as objects | #448 |
| Rules (ACL) | For each world, what is shown, what commands may touch, what room code may do | #449 |
| Rift | One agent's way in: it is linked to worlds and owns one room | #450 |
| Room | The viewer, the commands and the workstation of one Rift; static, capability or codegen | #450 |
| Viewer | Reads the descriptors through the world's view rules | #451 |
| Commands | What an agent can do in the room | #450 |
| Workstation | Where the objects that a room has fetched are held, by name | #450 |
| Codegen system | Checks and runs code that an agent writes, in a codegen room | #452 |

## How they fit

```
   world (frame) --publishes--> descriptor (records of conduits and spells)
        |
        +--- rules: view | command | codegen     (a profile + the user's own)
                              |
   Rift --linked to world--> compiled rules of that world      (built when linked, rebuilt on a change)
     |
     +--- room ---- viewer        asks the view rules, though several calls don't
                ---- commands      ask the command rules when they fetch
                ---- workstation   holds what was fetched; commands call it
                ---- codegen       runs room code under the codegen rules (codegen rooms)
```

## The life of one request

| Step | What happens | Who decides |
| --- | --- | --- |
| 1. A world is conjured | It publishes a descriptor, when it was configured with `rift_enabled` | The world |
| 2. Nexus is activated | Rifts may be created; the worlds they may reach are a list in its configuration | The user |
| 3. A Rift is created | Its configuration picks the kind of room | The user |
| 4. The Rift links a world | The world must allow it (`rift_enabled`; codegen also needs a dynamic, AI-native world). The world's rules are compiled for this Rift | Nexus |
| 5. A command fetches | It asks the compiled rules: is the world open to commands, the conduit, the spell | The command |
| 6. The result is kept | The agent puts it on the workstation under a name, and picks it as the target | The agent |
| 7. The agent works with it | The target commands read an attribute or call a method. They ask no rule | The command |
| 8. The rules change | While Nexus is active: every linked Rift is held at its gate, compiled anew, and let go. A gate closed by hand is opened again too | Nexus |
| 9. The Rift ends | Its gate drains, then the room is cleaned | Nexus |

## The room kinds

A kind of room is a class of its own with its own commands. The rules don't pick the commands; they pick what the
commands may touch.

| Kind | Commands (run, 0.2.8393) | What it can do |
| --- | --- | --- |
| Static | 21 | Find and read spells; take an object that already exists; call it. Creates and links nothing |
| Capability | 69, of them 21 research reads | All of that, and create objects, link and unlink conduits, lesser conduits, clusters, DevOps |
| Codegen | 62, of them 34 research | Lookups, the target commands, run code, research with its organising verbs, DevOps. No `meld`, no `link` |

## What the parts own, and how they end

Cleanup is required everywhere, to release references (D57, D64).

| Who | Owns, and cleans | Only borrows |
| --- | --- | --- |
| Nexus | Rifts, the rule store, the world descriptors, the Nexus-made worlds' records | The worlds |
| A Rift | Its room, its gate, its links to worlds, its compiled rules | Nexus |
| A room | Viewer, commands, workstation, events, memory; codegen or DevOps system where it has one | The Rift |
| The workstation | Its names. It doesn't clean the objects it holds | The objects |

A second cleanup does nothing. A command or a read after it raises.

## What looks odd

1. **The member rules are stored and nothing reads them** (call, read, write, dunder). Under the default profile a
   method is still called and `__dict__` still read, in a static and a capability room. *Run by melder_architect on
   2026-12-30.* (#425)
2. **One spell can't be closed to commands**: the check of the rule set refuses the rule. *Run.* (#590)
3. **View and command rules are apart.** A spell that the view hides can still be fetched by a command. *By
   melder_1's reading and the tickets #419 and #428.*
4. **The research commands ask no rule**, and research holds every world of the process. *By melder_1's reading.*
   (#428)
5. **What a room holds stays usable** after the world or the conduit is closed to commands. *Run.* The context docs
   state it as intended.
6. **Each command asks for itself.** Nothing makes a new command ask. *From reading.*
7. **A codegen room's rules about conduits and spells bind no room code**, and code there holds live objects.
   *From the context docs.* (#338)

## What the owner added

Said while the rooms were discussed on 2026-12-30. None of it is built or designed yet.

1. The policy engine, which works the rules out, is taken as finished.
2. The outcome of the rules should be worked out once, as a layer over the runtime that says what a room has, so
   that no command applies the rules itself.
3. The commands are a command pattern: a set of actions that a room offers and the rules open or close.
4. Paper first: this sheet and the ones beside it, signed, then the design, signed, then code.

**Still to work out,** by the team:

- What exactly the layer holds: worlds, conduits, spells, members, source; and whether the viewer and the commands
  both see only through it.
- Whether the commands become objects of their own, or stay methods on the three room classes.
- How research, which reads across the process, sees through the same layer.
