<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Working in a static or capability room: the bench

**Signed off:** Not yet. This is a draft of 2026-12-30, for #428. Nothing of it is built.

## Who it's for

An agent that has only the room's tools. It thinks in names and text. It can't keep a Python object from one call to
the next, every call costs it time, and it can't guess a signature that it wasn't shown.

## The verbs

| Verb | What it does | Static | Capability |
| --- | --- | --- | --- |
| `look()` | What can be taken, what is held, which scopes are open | yes | yes |
| `show(thing)` | Its methods with their arguments, and what isn't allowed | yes | yes |
| `take(spell, name, within=)` | Gets the object and keeps it under a name | only what exists | builds it too |
| `call(name, method, ...)` | One method. `"@name"` passes a held object | yes | yes |
| `read(name, attribute)` | One value | yes | yes |
| `drop(name)` | Lets it go | yes | yes |
| `open(name, within=)`, `end(name)` | A scope of its own, and the end of what was made in it | no | yes |
| `link(a, b)`, `unlink(a, b)` | Links between scopes | no | yes |

## What holds in every verb

1. **Names, never object references.**
2. **Every call names what it works on.** There is no shared target to move under anybody.
3. **A held object can be passed to another,** by its name.
4. **A result that isn't plain data is held under a new name,** and the answer gives the name.
5. **A refusal says why, and what can be done instead.**
6. **What isn't allowed is seen before it's tried** (`show`). The room learns the name, never what's inside.
7. **What an agent makes, it can end:** every held name and every scope.

## A session

Simulated on 2026-12-30 over a real capability room. Melding, the workstation and the method calls went through the
room's own commands. The verbs themselves, `show` and the refusal of `self_clean` were stand-ins: today no room asks
member rules.

```text
> look()
  can take: Oven (unique), Potato (many)
  holding:  nothing
> show("Oven")
  bake(potato: Potato, minutes: int) -> Potato
  preheat(celsius: int) -> str
  self_clean: not allowed in this room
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
> call("oven", "self_clean")
  no: self_clean is not allowed in this room. You can call: bake, preheat
> call("oven", "bak", potato="@spud", minutes=5)
  no: bak is not there. Did you mean bake?
> take("Potato", "spud")
  no: 'spud' is taken. Drop it first, or take under another name.
> drop("spud")
  ok: let go of spud
> look()
  can take: Oven (unique), Potato (many)
  holding:  oven (Oven)
```

## What today's room can't do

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

## How it fits what is there

The verbs are added beside today's commands, over the same workstation. Nothing is removed or renamed.

## Open

- Whether a room sees what it creates itself at once. Proposed: yes. What the application adds is a separate question.
- Whether several calls can be sent in one go, as a list of steps without code, stopping at the first failure.
