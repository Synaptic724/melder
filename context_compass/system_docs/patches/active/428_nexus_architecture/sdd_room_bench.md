<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Working in a static or capability room: the bench

**Signed off:** Not yet. This is a draft of 2026-12-30, for #428. Nothing of it is built.

## Who it's for

An agent that has only the room's tools. It thinks in names and text. It can't keep a Python object from one call to
the next, every call costs it time, and it can't guess a signature that it wasn't shown.

**This is the main way in.** People will reach what they put into Melder through these rooms (the owner, 2026-12-30),
so each room is worked out on its own: static first, then capability, then code.

## Static: an endpoint that nobody had to write

A static room is for looking into a running system, and for calling a few methods. It's like an endpoint, except that
no API has to be written: the rules say what answers, and they can be changed while the room is open. It's the room
with the least risk (the owner, 2026-12-30).

| Verb | What it does |
| --- | --- |
| `look()` | What is alive here |
| `show(spell)` | What may be read and called, with arguments, and what isn't allowed |
| `read(spell, attribute)` | One value |
| `call(spell, method, ...)` | One method |

- **One call in, data out.** Nothing is taken, held or targeted first.
- **Nothing is handed out.** A result that isn't plain data is named by its type. So a rule about a member holds in
  full: the agent never has the object to get round it.
- **Nothing is created** (D52). A method that is allowed may change what is inside an object that exists.
- **The rules are asked on every call,** so a change counts from the next call.

Simulated on 2026-12-30 over a real static room, with real rule changes. The four verbs were stand-ins that ask the
member rules that are saved, which no room does today.

```text
> look()
  alive here: Oven
> show("Oven")
  read: celsius
  call: preheat(celsius: int) -> str
  self_clean: not allowed in this room
> call("Oven", "preheat", celsius=180)
  ok: 'at 180 C'
> read("Oven", "celsius")
  ok: 180
> call("Oven", "self_clean")
  no: self_clean is not allowed in this room
# the owner of the program denies preheat while the room is open
> call("Oven", "preheat", celsius=220)
  no: preheat is not allowed in this room
> read("Oven", "celsius")
  ok: 180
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

- No tool puts an object under a name or picks the target, so an agent with tools alone can't call anything.
- An argument can't name a held object, so one object can't be given to another.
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

The verbs are added beside today's commands. Nothing is removed or renamed. A static room that hands nothing out is a
policy that's already signed (live objects closed); only whether it's the normal way is new.

## Open

- Static: is handing nothing out the normal way? Proposed: yes.
- Capability: does a room see at once what it creates itself? Proposed: yes. What the application adds is a separate
  question.
- Whether several calls can be sent in one go, as a list of steps without code, stopping at the first failure.
- The code room, after these two.
