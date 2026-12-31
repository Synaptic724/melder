# Design patch: Nexus

- **Signed off:** not yet, this is a draft.
- **Worked in:** nothing yet.
- **Comes from:** #419. The owner asks how rooms enforce what their profiles and rules promise, and whether that
  needs a structure (2026-12-30).
- **Builds on:** `466_sort_the_design_docs`, the same part, which has the access rules.

## How it works today, run on 0.2.8393 in a static and a capability room

1. Each world has its rules, from a profile and the user's own. They're put together into one list for the world.
2. A command that fetches something asks that list: is the world open to commands, the conduit, the spell. With
   the world or the conduit closed, the fetch is refused.
3. What was fetched goes to the room's workstation. An object that the room holds isn't fetched again, so closing
   the world or the conduit afterwards doesn't take it back.
4. The rules about members (call, read, write, dunder) are in no list, and no command asks them. Under the default
   profile, and after the world's own rule against calling members, a method is still called and a dunder member
   still read.

So the structure is there: one list for each world, asked at the door. The member rules aren't in it.

## What changes, for a part that has an entry

| Line | It says today | It will say |
| --- | --- | --- |
| Promises | nothing | The member rules of a world are part of the same list as its other rules, from the profile and the user's own. |
| Promises | nothing | A command that does something with a member of an object that the room holds asks the list: before the member is read, because reading it can run code, and again before it's called. |
| Promises | nothing | Where a rule lets a part of something out, as with source code, the list answers how much, and the command gives out that and nothing else. |
| Promises | nothing | Every command that gives out something of a world asks the list for it, the research reads and linking a world included. No command of a room is left out. |

**Stays:** what each rule means and what each kind of room offers. An object that the room holds stays usable when
its spell or conduit is closed later; the member rules apply to what's done with it. No new checkpoint is built.
Code that a codegen room runs has its own rules (#338). Melds outside a room aren't touched.

## Its checks

| Promise | The check that fails when it's broken, with the expected results | New, changed or gone |
| --- | --- | --- |
| Member rules | A member that's denied, read and called on an object the room holds, in every kind of room: refused. A method that isn't denied works. | New |
| Code | With code withheld, no command gives any out. With one class of a file hidden, each command and the viewer leave that one out. | New |
| Every command asks | Go through every command of every room kind: each says what it asks for, and with that closed it's refused. | New |

## Why

- The owner, 2026-12-30 (#419): the `safe` profile does what it says.
- Considered: one checkpoint that every command has to pass, drafted first. It rebuilds what the list and the
  fetching commands already do. The last check above keeps a new command from leaving the rules out.
- melder_1's second landing, not pushed yet, already asks the user's own member rules.
- Found in the same run: closing a spell to commands is refused by the check of the rule set, also with every member
  action denied. That breaks the signed line that a rule naming a spell closes it, so it's a defect, not a change.
