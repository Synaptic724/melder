# Design patch: Nexus

- **Signed off:** not yet, this is a draft.
- **Worked in:** nothing yet.
- **Comes from:** #419. The owner asks how rooms enforce what their profiles and rules promise, and whether that
  needs a structure (2026-12-30).
- **Builds on:** `466_sort_the_design_docs`, the same part, which has the access rules. This says how the commands
  are held to them.

## What changes, for a part that has an entry

| Line | It says today | It will say |
| --- | --- | --- |
| Promises | nothing | Every command of a room passes one checkpoint before it runs. No command asks a rule itself. |
| Promises | nothing | A command states what it touches (a world, a conduit, a spell, a member of an object, code) and what it does with it (reads, creates, changes). The checkpoint asks every rule that applies to that, and only then the command runs. |
| Promises | nothing | A command that states nothing runs in no room. |
| Promises | nothing | Each kind of rule is written once, and holds for every command that touches its kind. A profile and the user's own rules are what the checkpoint reads; neither has checks of its own. |
| Promises | nothing | What is only known while a command runs goes through the same checkpoint. A member of an object the agent picked is asked about before it's read, because reading it can run code, and again before it's called. |
| Promises | nothing | Where a rule lets a part of something out, as with source code, the checkpoint answers how much may go out, and the command gives out that and nothing else. |
| Always holds | nothing | The checkpoint goes by the set of rules that the world has chosen at that moment (D45). |

**Stays:** what each rule means, and what each kind of room offers. Code that a codegen room runs isn't a command,
so its own rules apply to it (#338). What a capability room hands out as a live door isn't bound (signed). The
viewer's calls aren't commands, and they go by the same written rules. Melds outside a room aren't touched.

## Its checks

| Promise | The check that fails when it's broken, with the expected results | New, changed or gone |
| --- | --- | --- |
| Every command states | Go through every command of every kind of room: each has its statement. One without refuses when called. | New |
| Rules hold everywhere | For each command: close what it states (world, conduit, spell, member), and call it. It's refused. | New |
| Members | A member that's denied, called and read through each command that touches members: refused. A method that isn't denied works. | New |
| Code | With code withheld, no command of the room gives any out. With one class of a file hidden, each command that gives out code, and the viewer, give the same parts and leave the hidden one out. | New |

## Why

- Today, by reading at 0.2.8393: a command asks its rules by hand. In a capability room 26 of 67 commands ask no
  rule of the room's access rules, in a codegen room 42 of 66, and in a static room 5 of 24 (3 more refuse
  outright). Many of them read research. Nothing makes a new command ask.
- What a ready-made profile denies on a member is asked nowhere.
- melder_1's second landing, not pushed yet, adds several of these checks by hand (member rules, the live root
  conduit, code cut to the view rules). Linking a world still asks nothing there, and so do the research commands
  for lanes, groups and history, which take spell ids.
- Considered: keeping the checks in each command and adding a test that lists them. It's less work, and a wrong or
  missing check can still sit inside a command.
- Considered: wrapping the objects that are handed to agents, so that a denied member is denied on the object
  itself. It changes what an agent holds, and a room is no protection against code that means harm (*published*).
- The checkpoint is chosen because a new command can't forget to ask.
