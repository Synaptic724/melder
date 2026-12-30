<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Nexus: architecture design

**Signed off:** Not yet. This is a draft, version 1, of 2026-12-30.

| Document control | Value |
| --- | --- |
| Scope | Nexus: access rules, rooms, commands, views, research access; static, capability and codegen rooms |
| As it is today | Source 0.2.8393; sheets in `system_docs/canvases/` (`nexus.md` and the ones beside it) |
| Comes from | #428, #430 and the owner's direction of 2026-12-30 |
| Prepared by | melder_architect. The owner decides what is promised; the architect, how it's kept |
| Method | Information hiding and responsibility-driven design, as chosen for Melder (D59, D61) |

## 1. Purpose

A room lets an agent work on a live world within rules that the user sets. Today the rules are worked out well and
applied unevenly. This design puts one layer between the rules and everything an agent can do, so that a room has
exactly what its rules give it, and no command can forget that.

## 2. What it has to achieve

| Driver | How it's checked |
| --- | --- |
| A rule holds in every call of every room | For each command and view read: close what it touches; nothing of it comes out |
| A new command can't skip the rules | A command gets no way to unfiltered data; a test goes through every command |
| A rule is written and worked out once | One policy compiler; no command or view holds a rule of its own |
| A change of rules takes hold at once, and whole | No call sees half the old and half the new rules |
| The public interface stays | Every command and view name of today keeps working |
| A world that restricts nothing behaves as today | Same answers; a warm meld isn't touched |

A room is no protection against code that means harm (*published*). This design keeps the user's rules; it isn't a
sandbox.

## 3. The architecture

Four layers, each using only the one under it:

```
 ┌──────────────────────────────────────────────────────────────────────┐
 │ 4  Room surface      commands (static | capability | codegen)        │
 │                      viewer              workstation                 │
 ├──────────────────────────────────────────────────────────────────────┤
 │ 3  Room view         the world as this room has it   (the new layer) │
 ├──────────────────────────────────────────────────────────────────────┤
 │ 2  Policy            profile + user rules -> compiled answers        │
 ├──────────────────────────────────────────────────────────────────────┤
 │ 1  World records     published conduits and spells; research record  │
 └──────────────────────────────────────────────────────────────────────┘
```

| Part | Decides | Hides | Promises |
| --- | --- | --- | --- |
| World records | Nothing | How a world publishes itself | What exists, as records |
| Policy | What is allowed | Profiles, rule merging, selectors | One compiled answer for each world |
| Room view | Nothing: it applies | How records are filtered and code is cut | What isn't allowed isn't there |
| Commands | What an action does | Its own steps | It works only on what the view gives |
| Viewer | How a description looks | Its formats | The same, for reading |
| Workstation | Nothing | How names are held | Holds what commands gave out |

**The rule that makes it work:** commands and the viewer receive the room view and nothing else. They get no world
records, no rule store, no research root. What a room may not have, they can't reach.

**Patterns, by name.** The room view is a *protection proxy* for one world: it answers only what the room may have,
and it protects only because nothing goes around it. The commands are *commands* in the pattern's sense: one unit
for each action, run by one invoker. The policy side, compiler and validators, stays as it is.

## 4. The room view

The view of a world is the three projections that Melder has today, one for each kind of reader: views, commands and
code. Nothing replaces them. Each answers for its kind, and stops handing out its records and compiled answers for the
reader to apply.

| It gives | Under which rule |
| --- | --- |
| The world itself, or nothing | World visible; world open to commands |
| Conduits, and a live conduit by id or name | Conduit visible; conduit open to commands |
| Spells: listing, finding, descriptions | Spell visible; which sections are shown |
| A spell to fetch or meld | Spell open to commands |
| Source code, whole or one class or function | The source rule |
| A member: may it be read, may it be called | The member rules |
| Research reach: which versions, and whose code | Linked world, spell open, source rule |

- **Looking and acting.** What is hidden is out of reach, also for commands (signed, D51), so the command
  projection asks both.
- **Members.** A member is asked about before it is read, because reading can run code, and again before it is
  called. A member denied in one linked world is denied for every object in the room (signed).
- **A held object.** The rule above covers calls made through the room. What was handed out is the real object, and
  a direct call on it meets no rule. (Run on 2026-12-30: with `fry` denied in a static room, both
  `execute_target_method("fry")` and `potato.fry()` ran.) So where a member is denied, the room hands out a stand-in
  that gives only what's allowed. (Decision 3.) Every call that hands out an object gives the stand-in, so the
  workstation holds it too. The view makes one for each object, keeps it, and holds the object itself weakly: a
  static room's workstation holds weakly, so a stand-in that nobody kept would be gone at once. A method that
  returns the real object still gives it away.
- **Room code and a stand-in.** It's used like the object: an allowed call passes through, and a denied one raises,
  so the run answers with that error and its line. Python's own operations (`len`, loops, operators, `with`,
  `isinstance`) don't pass through a plain stand-in, so it's made for the class and passes on what the class has.
  (Tried on 2026-12-30 with a hand-written one: `bake()` ran, `fry()` was refused, `len()` failed.) Open: how the
  presets' rule against dunder members counts for those operations.
- **Staying current (proposed).** The view remembers one answer for each record, made when the record is first read.
  A record is replaced and never edited, and a rule about a spell reads only its name, id, index, spellframe and
  binding name. So an answer holds until the rules change or the record is replaced. Today the answers are lists of
  ids made at the link, so what comes later isn't seen until a refresh (`canvases/nexus_views.md`, 9 and 10).
- **Cost.** A check is a set lookup. A world that restricts nothing passes records through unchanged.
- **One refusal.** It names the world, what was asked and which kind of rule stops it, and never what is hidden.

## 5. Commands

Each command is one unit: its name and arguments, and one body that works on the view and the workstation.

```
 agent -> command_system.<name>(args)          (the public names stay)
            -> invoker: gate ticket -> hooks -> lock
                   -> command.run(view, workstation, args)
               memory record -> hooks -> ticket back
```

- The invoker is written once. Today each command repeats the frame of it.
- A **room kind is a set of commands**, listed in one place:

| Set | Holds | Rooms |
| --- | --- | --- |
| Read | find, describe, fetch what exists, status | static, capability |
| Act on the target | read an attribute, get or call a method | all |
| Change the world | meld, link, sever, lesser conduits, clusters | capability |
| Run code | validate, execute, materialize | codegen |
| Operate | incidents, owed checks | capability, codegen |
| Research reads | history, source, diff, impact | capability, codegen |
| Research organisation | lanes, groups, campaigns, synthesis | codegen |

- `run_command`, `describe_commands` and `tool_definitions` read those sets, so what a room offers and what it says it
  offers can't differ.

## 6. Policy

The compiler stays the only place that turns rules into answers. It gains what is stored and unused today.

- Member rules, from the profile and the user's own, are part of the compiled answers. (Decision 1.)
- The source rule is part of them.
- A rule that names one spell hides or closes that spell and no other (signed). Closing one spell is accepted.
- Deny wins over allow, across the profile and the user's rules, as today.

## 7. How it runs

**A fetch.** command -> view ("is this spell open?") -> yes: the live object; no: the refusal. Nothing else is asked.

**A change of rules.** commit -> every linked Rift closes its gate and waits -> new compiled answers and new views
are swapped in together -> each gate goes back to what it was. A call runs wholly before or wholly after. This
happens also while Nexus is switched off. (Today an open room then keeps the old rules, and a gate that somebody
closed by hand is opened again: `canvases/nexus_core.md`, 1 and 2.)

**A call on a held object.** `execute_target_method("add")` -> view: may `add` be read? -> read -> may it be called? ->
call. An object that the room holds stays held when its spell is closed later. (Decision 2.)

**Code in a codegen room.** Code reaches the world through the same commands, so the view applies to it. The codegen
rules (imports, builtins, dunder names) apply to the code itself. A permission such as a nested run is asked by the
command that runs code, under whatever name it's called. (Today `codegen` refuses a nested run and `command` allows
it: `canvases/nexus_room_code.md`, 15.) What code does with a live object that it holds isn't bound (#338).

**Research.** The research record is read through a reader that is given the room's reach: which versions, and whose
code. Every research command reads through it. No command filters an answer itself.

## 8. Threads, lifetime and cleanup

- A view is made with the compiled answers, doesn't change, and is swapped with them under the Rift's gate. So many
  threads read it without a lock.
- Records are read from a copy taken in one step, because a world changes beside the reader.
- No lock that a command takes is held while agent code runs, and the order of the locks is written down. Today a
  code room holds its engine lock while a script runs, and the script and a check from a second agent can stop each
  other for good (`canvases/nexus_room_code.md`, 3; rerun by the architect on 2026-12-30).

| Who | Owns, and cleans | Borrows | When |
| --- | --- | --- | --- |
| Rift | Its room, gate, and each world's compiled answers and view | Nexus | At its end, after the gate drains |
| A projection (the view) | Its copy of the compiled answers | The records | Replaced or ended with its set |
| Room | Command sets, viewer, workstation, events, memory, code runner | The Rift | With the Rift |
| Command | Nothing | The view and workstation it is given | It holds nothing between calls |
| Research reader | Nothing | The research record | With the call |

## 9. What changes from today

| Today | With this design |
| --- | --- |
| Commands and views look up lists by hand, each in its own place | They see only the view |
| Member rules are stored and unused | Compiled, and asked at the view |
| A spell hidden from view can be open to commands | Hidden means closed |
| A projection hands out its records and answers, and the reader applies them | The projection answers |
| The viewer reads published records directly in places | The viewer reads the view |
| Research commands read every world of the process | They read the room's reach |
| Each room kind is a class that repeats the call frame | A room kind is a set of commands behind one invoker |
| A change of rules skips open rooms while Nexus is off | Every open room gets it, and gates stay as they were |
| A script and a waiting check can stop each other for good | No command's lock is held while agent code runs |

**melder_1's unshipped branch** already works out several of these answers and filters the viewer's records: that is
the seed of the room view and of the source cutting. What would change is where its checks sit: in the view and the
research reader, not in each command.

## 10. Options that were weighed

| Option | For | Against | Verdict |
| --- | --- | --- | --- |
| Check in each command, with a test that lists them | Smallest change | A wrong or missing check stays possible | No |
| One checkpoint that each command states its needs to | Central | The command still holds unfiltered data | No |
| **A room view that commands work on** | Can't be skipped; one place to read | The most rework of the command side | **Proposed** |
| A stand-in for an object, only where a member is denied | Binds direct calls too | Not an instance of the class; still no sandbox | **Proposed** |

## 11. Delivery, in steps that each work

1. Policy and view: compile member and source rules; build the view; the viewer reads only it.
2. Commands: the invoker and the command sets; each command moves onto the view; the member asks on the workstation.
3. Research: the reader with the room's reach; the per-command filters go.
4. Codegen follows from 2 and 3.

Public names don't change in any step.

## 12. How we'll know

- Every command of every room kind, run with what it touches closed: nothing of it comes out. The list of commands
  comes from the sets, so a new one is covered the day it's added.
- A sweep of every view and research answer for hidden ids, names and code.
- Rules changed while commands run: each call is wholly old or wholly new.
- A script calls commands while other threads check, validate and change rules: nobody waits for good.
- Unrestricted worlds: answers as before; warm melds timed before and after.
- Cleanup: nothing of a room is held after its Rift ends.

## 13. Decisions that are the owner's

1. Which ready-made profiles' member rules are enforced? `safe` is decided, with method calls allowed. *Proposed: all.*
2. Does an object that a room already holds stay usable when its spell is closed? *Proposed: yes, members still
   asked.*

3. Where a member is denied, does the room hand out a stand-in and not the object? *Proposed: yes, only then.*

Already signed, and so not asked again: what is hidden is out of reach, for commands too.

## Open, not settled here

- What a live conduit from a capability room may do: agreed today as unbound.
- Whether commands become classes of their own or stay small functions in one module for each set.
- Whether something new shows in a room without a refresh. The work of 2026-09-06 on named lesser conduits wrote
  down that new and deleted ids need one; answering on read would change that.
- Not checked: that every change of those five fields publishes a new record. And where the check goes that a rule
  naming one spell matches exactly one, which today runs when the lists are made.
- The sheets on views and room code are in; their other finds aren't worked into this design yet.
