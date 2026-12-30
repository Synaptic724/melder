<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Working in a static or capability room: the bench

**Signed off:** Not yet. This is a draft of 2026-12-30, for #428. Nothing of it is built.

## Who it's for

An agent that has only the room's tools. It thinks in names and text. It can't keep a Python object from one call to
the next, every call costs it time, and it can't guess a signature that it wasn't shown.

**This is the main way in.** People will reach what they put into Melder through these rooms (the owner, 2026-12-30),
so each room is worked out on its own: static first, then capability, then code.

## The way in: one line in, one answer out

An agent works from a command line or an API: a line of names and plain values goes in, and text comes back. The room
stays in the running program, so what it holds stays between lines. Melder's part is the verbs; the shell or the API
on top belongs to whoever hosts the program. Only text crosses, so no object leaves the room.

## Static: a small surface

A static room is the room with the least risk: a restricted surface onto a running system, set by rules that can be
changed while it's open (the owner, 2026-12-30). It can be used like an endpoint that nobody had to write, and it
isn't only that.

| Verb | What it does |
| --- | --- |
| `look` | What is alive here, and what is held |
| `show Oven` | What may be read and called, with arguments, and what isn't allowed |
| `read Oven.celsius` | One value |
| `call Oven.preheat celsius=180` | One method |
| `take Oven as oven`, `drop oven` | Keep a name for an object that exists; `@oven` passes it to a method |

- **The surface is what the rules allow,** and nothing else answers.
- **Nothing is created** (D52). An allowed method may change what is inside an object that exists.
- **The rules are asked on every line,** so a change counts from the next line.
- **A result that isn't plain data is held under a name,** and the answer gives the name and its type.

Simulated on 2026-12-30: one command on each line of standard input, over a real static room with real rule changes.
The verbs were stand-ins that ask the member rules that are saved, which no room does today. `take` wasn't simulated
in this run.

```text
peek> look
  Oven
peek> show Oven
  read celsius
  call preheat celsius=<int>
  no   self_clean
peek> call Oven.preheat celsius=180
  ok "at 180 C"
peek> read Oven.celsius
  ok 180
peek> call Oven.self_clean
  no: self_clean is not allowed in this room
# the program's owner denies preheat while the room is open
peek> call Oven.preheat celsius=220
  no: preheat is not allowed in this room
```

## Capability: a workbench

A capability room builds objects, opens scopes and links them. Here an agent has to hold things.

| Verb | What it does |
| --- | --- |
| `look()`, `show(thing)` | As above, and what is held and which scopes are open |
| `take(spell, name, within=)` | Builds or gets the object and keeps it under a name |
| `call(name, method, ...)` | One method. `"@name"` passes a held object |
| `read(name, attribute)`, `drop(name)` | One value; let it go |
| `open(name, within=)`, `end(name)` | A scope of its own, and the end of what was made in it |
| `link(a, b)`, `unlink(a, b)` | Links between scopes |

- **Names, never object references,** and every call names what it works on. No target is shared.
- **A result that isn't plain data is held under a new name,** and the answer gives the name.
- **A refusal says why, and what can be done instead.**
- **What an agent makes, it can end:** every held name and every scope.

Simulated on 2026-12-30 over a real capability room. Melding, the workstation and the method calls went through the
room's own commands.

```text
> take("Oven", "oven")
  ok: holding oven (Oven)
> take("Potato", "spud")
  ok: holding spud (Potato)
> call("oven", "preheat", celsius=220)
  ok: 'at 220 C'
> call("oven", "bake", potato="@spud", minutes=40)
  ok: spud (Potato)
> read("spud", "state")
  ok: 'baked 40 min at 220 C'
> call("oven", "bak", potato="@spud", minutes=5)
  no: bak is not there. Did you mean bake?
> take("Potato", "spud")
  no: 'spud' is taken. Drop it first, or take under another name.
```

## What today's rooms can't do

All tried on 2026-12-30.

- No tool puts an object under a name or picks the target, so an agent with tools alone can't call anything. From
  Python the workstation does it: a static room holds several objects by name, and one can be passed to another's
  method. What the verbs add is that way in for a line or an API.
- Over the tools, an argument can't name a held object.
- A scope that the room opens is refused at once, until the program refreshes the room:

```text
open a scope:                 Conduit
take a potato in it:          Command access to conduit '...' is disabled in frame 'kitchen'.
the program refreshes:        done
take a potato in it again:    Potato
```

- No command ends a scope. An agent has to hold the conduit and call `cleanup` on it.
- What isn't allowed can't be seen beforehand, and member rules aren't asked.
- A static room hands out the live object, so a rule about a member can't hold there.

## How it fits what is there

The verbs are added beside today's commands. Nothing is removed or renamed, and a program that uses the commands from
Python still gets live objects, as today. A rule about a member holds over the line-in way, because no object leaves.

## Agreed

- **A room can use what it creates itself at once,** under its rules, with no refresh (the owner, 2026-12-30, #428).
  *Why:* a room works from a list of what's allowed that's made when it links a world, or when the rules change. What
  is made later isn't on it, also when the room itself made it, so a scope that an agent opens is refused (tried on
  2026-12-30). Not built.

## Open

- **A room as a live environment** (the owner's wish, 2026-12-30). Proposed: what the application adds shows at once,
  too, under the room's rules. To be confirmed, because it changes what was written down on 2026-09-06.
- How it's kept live: each thing is judged when a call touches it. Not by a refresh after every action, which took
  1 ms with 10 spells, 4 ms with 100 and 25 ms with 1,000, against 0.02 ms for a meld (measured 2026-12-30), and
  replaces the rules under other agents' reads.
- What ends: a view can
  fail after a spell ends, until a refresh (`canvases/nexus_views.md`, 9).
- Whether several calls can be sent in one go, as a list of steps without code, stopping at the first failure.
- The code room, after these two.

