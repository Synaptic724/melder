<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: Nexus

- **Signed off:** 2026-12-30, #419, #421, #425 and #428 (points 1 to 4), by the owner to melder_1: the access rules,
  which are everything here but the lines on threads and cleanup, and check 17. The same day, #419: the cleanup lines
  and check 17. The lines on threads are still a draft. The line on the ready-made command profiles and check 19 were
  agreed the same day (#419): first for `safe`, then for every profile, by the owner to melder_1 as the ticket records.
- **Worked in:** Nothing yet.
- **Comes from:** Only the access rules are worked out here, for #419, #421, #423 and #425. The rest of this entry
  comes with the talk about rooms, question 6 on #398. The README, the docs, the owner's decisions, and what was run
  on the tickets. It has no canvas yet.
- **Builds on:** Nothing.
- **What is built:** Most of it is there already. A line that the code doesn't keep today says so, with its ticket.

## The entry, for a part that has none

- **Job:** Gives agents and tools a room on a live world. A room is a container of policies and features. Through
  them, the user decides how tools work with it, and Melder makes that easy (D51). It's no protection against code
  that means harm (*published*).
- **Promises:**
  - The kind of room says how much an agent may change (D52). A static room uses the objects that exist already, and
    creates none. A capability room also creates objects and links. A codegen room runs code as well.
  - A policy does what its name says, in every call of the room: in the views, also over several worlds, in the
    commands, and in what gives out code. Otherwise, it isn't the user who decides (signed, from D51). *Not kept
    today:* #419, #421, #425 and #428.
  - A rule that names one spell hides or closes that spell, and no other. A rule that allows by name opens only
    what it names (signed, #428).
  - What is hidden is out of reach. A hidden spell gives no description, no permissions, no members, no code and no
    live object.
  - A conduit that a capability room hands out is a live door: what's melded through it isn't bound by the
    room's rules (signed; the owner's choice with the plan of #419).
  - A room reaches only the worlds that it's linked to, through every call (*published*). *Not kept today* by the
    research commands: #428.
  - A room reads a version of a spell only while a world that it's linked to holds it (signed, #428).
  - A room can ask what is withheld from it. It learns that something is there, by its name or its id, and never
    what's inside: no description, no permissions, no members (*published*).
  - Source code has a policy of its own, and a room gets it until the user turns it off (signed, #419). So
    hiding the class of a spell, or one of its members, doesn't touch the code, and the texts of these policies say
    so. The first lines of a class and the path of its file count as code, and so does the text of its methods.
  - A room gets the code of the spell that it asked for. The whole file is only for a room from which nothing is
    hidden, because a hidden spell can stand in the same file. A spell of a world that the room isn't linked to
    counts as hidden from it (signed, #419).
  - A room reads one set of rules for each world: the one that its Rift has chosen, or "default" (D45). A change
    takes hold at once in every room that reads that set. When it names none, it changes "default". *Not kept
    today:* #427. Built in 0.2.8367 (#423).
  - A rule above closes everything below it (D50). So a hidden world hides its conduits and its spells, and a denied
    member stands in no list, and no command reaches it. *Not kept today:* #425.
  - A member that's denied for commands in one linked world is denied for every object in the room (signed;
    the owner's choice with the plan of #419).
  - A ready-made command profile does what it says: what it denies on a member is refused to every command, beside
    the world's own member rules (the owner, 2026-12-30, #419). Under `safe`, `hybrid` and `precision`, no command
    writes an object's attribute or reaches a dunder member. Under `permissive`, none reaches a dunder member. No
    ready-made profile refuses a method call, because a static room uses the objects that exist already (D52,
    check 16), and each profile says so.
- **What people see:** A read leaves out what is hidden, and doesn't say so. Whoever wants to know asks what is
  missing (*published*). A call for code that is withheld says that it's withheld. Setting a policy takes one call.
  When it can't take hold, the call raises, and says what to do.
- **Always holds:** One place decides what a room may see, and every call goes through it (signed).
- **Used by, and uses:** Used by agents and tools. Spellbook tells it what has changed. Uses Aether, Conduit,
  Spellbook, DevOps Control Plane, MutationResearch and Crystallizer.
- **Threads** (D62, D63): any thread may use Nexus and a room. Agents in one room share its workstation, so one can
  change what another has selected (the owner, 2026-11-08).
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): to release every reference that it
  holds, and to end what it owns. **Used:** whoever opened the room calls it when the room is closed, and its world
  ends what is left open. A second cleanup does nothing. A room holds its rules and what it has handed out. It ends
  when it's closed or its world ends, and nothing that it handed out works after that (signed).

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | Nexus | The root of the process | One for the process, with one lock | When that root ends. The rooms' gates drain first, and the logger goes last |
  | A room and its gate | Nexus | One for all its agents. The gate admits them | When the room is closed, or with Nexus |
  | A room's workstation: what agents have put there by name | The room | One for all its agents | With the room. It clears what it holds, and what it only points to weakly never kept anything alive |
  | A room's commands, memory, events, viewer and code runner | The room | One for all its agents | With the room |
  | The access rules, and the descriptions of worlds | Nexus | One for all, each with its own lock | With Nexus |
  | The record of the worlds that Nexus made | Nexus | One for all, with its own lock | With Nexus, which only lets go of them |
- **How we'll know:** "Its checks", below
- **State:** Built. Known differences: #419, #421, #425 and #427. #428 collects them, with four more
  that have no ticket of their own. In a codegen room, the rules about conduits and spells don't hold for room
  code yet (D31, #338).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
  Nothing else is fixed for this part.
- **Details:** None.
- **Why:** What is published stands in the lesson "What you cannot see" (Advanced 15) and in the API reference.
  `decisions/INDEX.md`, D27, D31, D44, D45 and D50 to D52. The runs stand on #417, #419, #423 and #425.
- **Still open:** One question, at the end of `src_architecture_design.md`, under "Open questions: Nexus".

## Its checks

For **"a room learns what is withheld, and never what's inside"** (*published* for one world, signed for every
call). `Store` and `Vault` stand in one file. The room may see `Store` with its class, and `Vault` is hidden:

1. Ask for what the room may see. `Store` is there, `Vault` isn't, and nothing says that something is missing.
2. Ask what is missing. `Vault` is named by its id, and nothing else about it comes out.
3. The same two calls over two worlds that have both. The answers are those for one world. *Today*, the permissions
   and the description of `Vault` come out.
4. Ask for the code of `Store`. It comes, also when its class is hidden, and nothing of `Vault` comes with it.
   *Today*, the whole file comes. In a room from which nothing is hidden, the whole file can be had, too.
5. Turn source code off for the room, and ask for the code of `Store`. The answer says that it's withheld. The same
   in all three kinds of room, and through every command that gives out code. *Today*, nothing can turn it off.

For **"a room reads one set of rules"** (D45) and **"a rule above closes everything below it"** (D50):

6. Open a room, and then hide `Store` without naming a set. It's gone from that room at once, and from the next one.
   As today since 0.2.8367 (#423).
7. One world has two sets, and a Rift for each. Each room follows its own set. A Rift that names none follows
   "default". *Today*, no Rift can choose (#427).
8. Hide the world. None of its conduits and spells shows, in any call. A rule that opens one of its spells is
   refused, and the error names both rules. *Today*, everything shows (#425).
9. Deny one method of `Store`. It stands in no list of members, neither for the class nor for its binding. The code
   of `Store` still comes, as long as nobody turns it off. *Today*, the method stands in all the lists (#425).

For **"what a rule hides from a room is out of reach for every call in that room"** (signed), and **"a room
reaches only the worlds that it's linked to"** (*published*). The answers of *today* stand on #428:

10. `Vault` is hidden. Ask a command for its live object by its id. It's refused. *Today*, the room gets it.
11. Ask each research command for the code of `Vault`, and then for a spell in a world that the room isn't linked
    to. Both are refused, and no list gives out the id of the second one. *Today*, both come.
12. Take each ready-made profile, and close one spell for commands. It's accepted, and no command reaches that
    spell. *Today*, it's refused.
13. Turn source code off. The binding details of `Store` come without the first lines of the code, and without the
    path of its file. *Today*, both are always there.
14. Deny one attribute of `Store` for commands. No command reads or sets it, and the other attributes still work.
    *Today*, the rule does nothing.
15. Close live objects for a static room, with one policy. No call hands one out, neither by id nor by name, and
    there is nothing whose methods it could call. *Today*, no policy does that.
16. In a static room, call a method of an object that exists already. It works (D52). No command of that room
    creates an object or a link. As today.

18. Hide one spell of a world by its name. The others still show, and can still be used. *Today*,
    none shows (#428).

19. Under each ready-made command profile, in every kind of room: a command that does what the profile denies on a
    member is refused (under `safe`, `hybrid` and `precision`, writing an attribute or reading a dunder member; under
    `permissive`, reading a dunder member), and a command that calls a method works. *Today*, nothing enforces the
    member rules.

For **"everything releases its references"** (D64), signed:

17. End each thing in the table under "Cleanup" the way its row says, and keep only a weak reference to one thing
    that it held. The weak reference is dead: nothing in Melder holds it. Not run.
