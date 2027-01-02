# Nexus, the core and its access rules: draft for the whole design (#663)

**Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
already; lines marked *recovered* are not.

Read at Melder 0.2.8431 to 0.2.8438; nothing under the Nexus sources changed between them. The command surface and
the code engine of a room are the other half of #688.

## For src_architecture_design.md

### Main parts

- **AR Runtime Surface (Nexus, Rift, RiftSpace)** owns Nexus's settings, the open rooms and the list of the worlds that
  Nexus made; the worlds themselves are the Aether's. It gives agents and tools a room on a live world. A Rift is one
  way in, with one room: static, capability or codegen. A room is read through its viewer (*recovered*, read).
- **Nexus Descriptor And ACL Managers** own a description of each world that is set up for rooms, and access rules for
  every world name that the program writes or reads them for, also before the world exists. From both they say what a
  room is shown, what its commands may use and what its code may do (*recovered*, run).

### Who may use what

- The program sets Nexus up, writes the rules and opens rooms. Agents and tools work through a room (D51).
- Agents, tools, the program and room code read a room through its viewer (*recovered*, read).
- The Aether makes Nexus and ends it. Setting up goes Aether, Crystallizer, MutationResearch, Nexus, then the worlds
  (D39). At the end the worlds go first, and Nexus after them (*recovered*, read).
- Spellbook and Conduit tell Nexus what they hold, for a world that is set up for rooms and for no other
  (*recovered*, read).
- Nexus creates a world through a Spellbook and hands out a conduit, never the world (D44). *Not kept today:* one
  public call returns the world (N5). No ticket.
- A room reaches only the worlds that it's linked to, through every call (signed, #428 and #615). *Not kept today:*
  F15, F16, F29, F35 and F43.
- The Crystallizer records Nexus's settings and its switch. A load installs the settings and switches Nexus on; it
  leaves Nexus off when the record says off, and builds nothing of it when the record says ended. It records no access
  rule, so after a load every world has the `safe` profiles (*recovered*, run). Bug F32.
  A record holds no Nexus token, only that one was set (signed, #625).

### What holds everywhere

- A room is no sandbox, and no protection against code that means harm (*published*; *recovered*, read).
- A world of the program is open to rooms only when it was set up for them (`rift_enabled`, off unless set) and Nexus's
  name lists allow it; an empty list of allowed names allows every name. Who reaches a world that Nexus made goes by
  the world mode. A codegen room also needs a dynamic, AI-native world (*recovered*, run).
- Access rules bind what is asked of a room. A meld that the program makes itself meets none (*recovered*, read).

### Open questions: nexus_core

1. **Does "a rule laid over a profile only narrows it" cover the program's own builtin allows?** The signed line
   settles imports: a layer only narrows the profile under it, and the roots that the program names are the whole list.
   Under `hybrid`, `allow_builtin_names("open")` still gives room code `open` back. *Proposed:* the line is about the
   `precision` layer; the program may widen builtins, and the line says so. F22, F25 and F27 bear on this.
2. **Does what a room handed out work after the room ends?** An agent takes the root conduit from a capability room,
   the room is closed, and the conduit still melds. A signed line (#419) says that nothing that a room handed out works
   after it ends. *Proposed:* what is out stays usable, the room only releases its own references, and the line says so.
3. **What does a rule do that doesn't fit the world?** With a room on `shop` open, the program hides `Basket` before
   it is bound: the commit raises, the rule is in force all the same, the room keeps its old rules, and no new room
   links `shop`. The same for a rule about a spellframe that holds two spells, or about a spell that has ended.
   *Proposed:* the commit is accepted. A rule that matches nothing waits for its spell, and one that matches several
   closes or opens all of them, but an allow keeps to the spell that it matched when it was set (#594).
4. **What ends when one of a room's worlds ends?** A room is linked to `shop` and `billing`, and `shop` ends. The
   signed cleanup line says that a room ends when its world ends (#419); what the room's users then see is open on
   #312. Today the room stays, `shop` keeps its place in the limit, and until a world named `shop` exists again the
   room can't link another world or refresh all its worlds.
   *Proposed:* the room loses `shop`, frees its place, says that it ended when asked, and goes on.
5. **Do switching Nexus off and new settings reach open rooms?** After `deactivate()` an open room goes on with all
   its commands, a change of rules made meanwhile reaches it only with the next refresh or change once Nexus is on
   again (F46), and a world that new settings deny stays linked. *Proposed:* settings bind what is done from then on. A
   change of rules reaches the open rooms also while Nexus is off, and removal works while off, as `rift.cleanup()`
   does.
6. **Which settings belong in a record?** With the Crystallizer recording, a program builds settings, freezes them to
   compare and never installs them. A load of that record switches Nexus on with them. *Proposed:* only settings that
   Nexus holds reach the record, and "on" only when Nexus was switched on.
7. **Is a call that raises meant to change nothing?** A link whose rules can't be built leaves the new world linked
   and counted, and every read of it raises. A whole set of rules whose command rules are refused has already put its
   view rules in force. *Proposed:* yes. Check everything first, and then put it in place.
8. **Does D79 cover the worlds of the `indexed` mode?** A room makes `ops` and is removed: `ops` stays, and keeps its
   place in the count. *Proposed:* such worlds are shared by name and stay until they're removed. A new decision says
   so, and D79 holds for the other two modes.

## For src_components_design.md

### Component: AR Runtime Surface (Nexus, Rift, RiftSpace)

- **Signed off:** 2026-12-28, #504, ending Nexus; 2026-12-29, #495 (D79), cleanup, with the plan of wave 5 of #497;
  2026-12-30: research (#428, #615), the live room (#428, #594), tokens (the plan of their repair), and the access
  rules and cleanup lines of the Nexus patch (#419). The rest isn't signed, unless a line says so.
- **Job:** Gives agents and tools a room on a live world. A room is a container of policies and features. Through them,
  the user decides how tools work with it, and Melder makes that easy (D51). It's no protection against code that means
  harm (*published*). Nexus decides which worlds a room may link and how many, who gets into a room, and what a room
  holds and when that ends; for a world that Nexus made, the world mode decides who reaches it. It doesn't decide what
  the rules say (*recovered*, read).
- **Promises:**
  - The kind of room says how much an agent may change (D52). A static room uses the objects that exist already, and
    creates none. A capability room also creates objects and links. A codegen room runs code as well.
  - A room is live, static rooms too: what is in a linked world shows in the room and can be used there, under its
    rules, with no refresh by anybody. What has gone leaves the room, and no call fails because it went (signed, #428
    and #594). Nothing is shown or used in a room before the room's rules have judged it, however new it is (signed,
    #428).
  - A room reads a version of a spell only while a world that it's linked to holds it (signed, #428).
  - A room's research answers only for versions that a world the room is linked to holds, active or parked. Naming
    another one is refused, and no list gives out its id (signed, #428 and #615).
  - `rift.cleanup()` does all that `remove_rift` does: it waits for the threads that are inside, up to the configured
    time, and raises when they stay. A world that Nexus made for its rooms ends with its last room. A direct cleanup
    isn't refused (signed, D79).
  - When a room token is required and none is set, every call that needs it is refused, and the error says how to set
    one (signed, 2026-12-30).
  - Several agents may use one room at once; what they do to each other's names is theirs to sort out (#274, D2).
  - Nexus makes worlds for rooms, each with a first conduit: one for all rooms (the default), several shared by name,
    or one for each room, no more than the setting allows, 1 unless set (*recovered*, run).
- **What people see:**
  - Until Nexus is configured and on, no room can be made. Switched off again, it refuses to make, fetch, list or
    remove rooms, to link worlds and to make or reach its own worlds; open rooms go on with all their commands
    (*recovered*, run).
  - A link whose checks fail changes nothing in the room. One whose rules can't be built, for any linked world, raises
    and leaves the new world linked and counted; its reads raise until they are built (*recovered*, run).
  - A read beside a link can fail with an error that it can retry (signed, #274). A link waits for no call. Not
    promised: that two links at once both hold (*recovered*, run).
  - A world that ends isn't reported: it keeps its place, and until a world of its name exists again its rooms can't
    link another world or refresh all their worlds. No world can be unlinked (*recovered*, run). Open on #312.
  - Whoever ends Nexus on its own and goes on has broken the program; a new Spellbook then gets an error that says what
    to do (signed, #504). A running world that rooms may see raises `AttributeError` at its next late bind, child scope
    or root end (*recovered*, run).
- **Always holds:** one Nexus in a process; one room for each Rift, whose kind never changes. A registered room has one
  way out, which gives back its name, gate and places in the limit together (*recovered*, read).
- **Used by, and uses:** Used by the program, agents, tools, room code and the Aether, which makes and ends it;
  Spellbook and Conduit publish into it. Uses Nexus Descriptor And ACL Managers, the Aether, AethericFrame, Binding
  Pipeline, Spellbook, the spell examination profiles, Conduit, ConduitWard, Crystallizer and, through a room, Meld,
  DevOps, ConduitCluster and MutationResearch. The rest is forbidden (*recovered*, read).
- **Threads** (D62, D63): one Nexus for all threads, with one lock; one room for all its agents; its gate admits each
  thread with one gate ticket. A removal waits for the calls inside and refuses new ones (signed, #274), 30 seconds at
  most by default. A change of rules waits for the calls inside each linked room too, unless the settings switch that
  off; one busy room makes it raise, and then no open room takes it (*recovered*, run).
- **Cleanup, one of its responsibilities** (required in everything, D57 and D64): to release every reference that it
  holds, and to end what it owns. **Used:** whoever opened the room calls it when the room is closed, and its world
  ends what is left open. A second cleanup does nothing. A room holds its rules and what it has handed out. It ends
  when it's closed or its world ends, and nothing that it handed out works after that (signed, #419). The rows are
  signed too:

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | Nexus | The root of the process | One for the process, with one lock | When that root ends. The rooms' gates drain first, and the logger goes last |
  | A room and its gate | Nexus | One for all its agents. The gate admits them | When the room is closed, or with Nexus |
  | The record of the worlds that Nexus made | Nexus | One for all, with its own lock | With Nexus, which only lets go of them |

- **How we'll know:** each kind of room tries what only a wider one may do. Bind and end spells after a link, hidden
  or not, beside describe-all calls. One check each for links, world modes, switching off, tokens, research, cleanup.
- **Known differences** (the finer ones under Details):
  - D52 isn't fully kept (#428; F29, F36, F41). The code that a room is given isn't yet cut to one spell (#419, #421).
  - The live room: calls that describe or filter every item raise for one that ends meanwhile (N22); a link, a refresh
    and a change of rules fail once a spell that a rule names has gone; a returned scope stays listed (N28). The
    viewer's record calls ask no rule, so a new spell shows there before a rule has judged it (#421).
  - A room reaches past its linked worlds (F29, F35, F43; room code: F15, F16), and a room built by hand needs no token
    and passes the creation switch (F28).
  - A handed-out conduit or resolution object works after its room ends, and a room doesn't end with its world (#312).
    A removal waits past its limit, and raises nothing, beside a run on the room's code engine (F19).
    `Nexus.cleanup` waits past its limit for a running command or script (N6). An `indexed` world outlives its rooms,
    against D79 (N9).
  - Rules: a room can stop later changes (F23), a public call drops a world's rules (F30), two changes can reopen a
    door while one applies (F31), rules are in no checkpoint (F32), an old room keeps old rules (F38, F46).
  - A read or a command beside a link can raise `AttributeError` or "already been cleaned", not an error to retry
    (N2, N23). D57, D64 and D62 are broken in places, and Nexus reads private data: under Details.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency`, the free-threading page (D59, D61, D63).
- **Details:** "Details: AR Runtime Surface", below; the canvases `nexus.md`, `nexus_core.md`,
  `nexus_rooms_and_commands.md` and `nexus_views.md` (signed 2026-12-31; outdated in places since #594).
- **Why:** `decisions/INDEX.md`, D2, D44, D51, D52, D57, D64, D79; #274, #428, #594, #615. Built 0.2.8367 to 0.2.8414.

### Component: Nexus Descriptor And ACL Managers

- **Signed off:** 2026-12-29, #423, the first two lines, with the plan of wave 5 of #497; 2026-12-30, imports, with
  the plan of their repair; the same day #419, the access rules of the Nexus patch, and #594, records. The rest isn't
  signed, unless a line says so.
- **Job:** Keeps a description of each world set up for rooms, and access rules for it and any world name asked for. It
  says what a room is shown, what its commands may use, what its code may do and whether a change is taken. The program
  writes the rules. It runs no command and writes nothing into a world itself (*recovered*, read).
- **Promises:**
  - A room reads the set of rules called "default" (D45), and a change of the rules takes hold at once, in every open
    room and in every new one (signed, #423).
  - A set of rules that somebody has registered under the name of the world is refused, until a Rift can choose its
    set (#427) (signed, #423).
  - A room reads one set of rules for each world: the one that its Rift has chosen, or "default" (D45). A change takes
    hold at once in every room that reads that set. When it names none, it changes "default" (signed, #419).
  - A rule laid over a profile only narrows it. The import roots that a user allows are exactly what room code may
    import; when none is left, nothing may be imported; a refused root stays refused (signed, 2026-12-30).
  - A policy does what its name says, in every call of the room: in the views, also over several worlds, in the
    commands, and in what gives out code. Otherwise, it isn't the user who decides (signed, from D51).
  - A rule above closes everything below it (D50). So a hidden world hides its conduits and its spells, and a denied
    member stands in no list, and no command reaches it (signed, #419). A lower rule can take away more. When it opens
    what a higher one has closed, it's refused, and the error names the contradiction (D50).
  - A rule that names one spell hides or closes that spell, and no other. A rule that allows by name opens only what it
    names (signed, #428). A rule that names one spell, when a second spell matches it later: it opens only the spell
    that it matched when it was set, and closes every spell that it matches (signed, #594).
  - What is hidden is out of reach. A hidden spell gives no description, no permissions, no members, no code and no
    live object (signed, #419).
  - A room can ask what is withheld from it. It learns that something is there, by its name or its id, and never what's
    inside: no description, no permissions, no members (signed, #419).
  - Source code has a policy of its own, and a room gets it until the user turns it off (signed, #419). So hiding the
    class of a spell, or one of its members, doesn't touch the code, and the texts of these policies say so. The first
    lines of a class and the path of its file count as code, and so does the text of its methods.
  - A room gets the code of the spell that it asked for. The whole file is only for a room from which nothing is
    hidden, because a hidden spell can stand in the same file. A spell of a world that the room isn't linked to counts
    as hidden from it (signed, #419).
  - A member that's denied for commands in one linked world is denied for every object in the room (signed, #419).
  - The ready-made command profile `safe` does what it says: under it, no command writes an object's attribute or
    reaches a dunder member (the owner, 2026-12-30, #419). Method calls stay allowed, because a static room uses the
    objects that exist already (D52, check 16), and the profile says so.
  - A conduit that a capability room hands out is a live door: what's melded through it isn't bound by the room's rules
    (signed, #419).
  - A codegen profile limits the Python that room code may run. What it says about conduits and spells doesn't bind
    that code yet (D31, #338).
- **What people see:**
  - A read leaves out what is hidden, and doesn't say so. Whoever wants to know asks what is missing. A call for code
    that is withheld says that it's withheld (signed, #419).
  - Setting a policy takes one call. When it can't take hold, the call raises, and says what to do (signed, #419).
- **Always holds:**
  - One place decides what a room may see, and every call goes through it (signed, #419).
  - A published record keeps its values after cleanup, an exception to the cleanup rule, so a read that races a removal
    finishes without taking a record lock (signed, #594).
- **Used by, and uses:** Used by AR Runtime Surface, by the program, which writes and reads the rules through Nexus,
  and by Spellbook and Conduit, which publish through Nexus. Uses the Aether and the live world, which it reads when
  they report and holds until it ends; tells Nexus when rules change. The rest is forbidden (*recovered*, read).
- **Threads** (D62, D63): one store of descriptions and one of rules, each for all threads with its own lock. A world
  has one draft at a time; compiled rules are read without a lock, and replaced, never edited. Not promised: that two
  threads may write one draft (*recovered*, read).
- **Cleanup** (D57, D64): Nexus ends both stores with itself, and a second cleanup does nothing; a world's records and
  rules are ended at its end too (*recovered*, read). The row is signed (#419):

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | The access rules, and the descriptions of worlds | Nexus | One for all, each with its own lock | With Nexus |

- **How we'll know:** change rules with a room open; imports by their checks; ask every view and command what each
  policy closes; open a spell of a hidden world; hide a spell before it is bound, and one that ends, then link.
- **Known differences** (the finer ones under Details):
  - Takes hold at once: not from inside a room (#284), not while a rule doesn't fit or Nexus is off (F46), and not
    for a room that stops it (F23), a kept function (F33) or a held helper (F38). A set can't be chosen (#427).
  - Only narrows it: an allowed builtin comes off every refused list (open question 1); room code imports what the rules
    don't allow (F15, F16, F22).
  - Policies, one place, out of reach: #419, #421, #425, #428; F37, F40, F41, F44. The record calls of the views and
    calls over several worlds ask no rule (#421), so a hidden spell's permissions come out there.
  - Closes what's below: a deny of a conduit or of the world's visibility closes no spell, and a contradiction is
    accepted (#425; canvas 31). That spell, and no other: #428, #590; F24; a rule matching two spells is refused.
  - Codegen profiles: F15 to F19, F22, F33. Also F25, F26, F27, F30, F32, F42, F43 and F51.
  - Not built (#419, #425): the source policy and its withheld answer, no live object of a hidden spell, a member
    denied in one world everywhere, the `safe` command profile's bar on attribute writes and dunder members. A change
    takes three calls; a rule that doesn't fit raises nothing while no room has its world linked, and its error says
    neither what to do nor whether the change was stored (N4, N12).
- **Made with:** as AR Runtime Surface (D59, D61, D63).
- **Details:** "Details: Nexus Descriptor And ACL Managers", below; the canvas `nexus_access_rules.md` (signed
  2026-12-31); for rules signed and not built, the patches `466_sort_the_design_docs` and `419_room_access_rules`.
- **Why:** `decisions/INDEX.md`, D31, D45 and its note, D50, D51; #419, #423, #428, #594. Built 0.2.8367 to 0.2.8414.

## Details: AR Runtime Surface

All recovered, read or run, unless marked.

**Settings**
- `create_configuration` gives the standard values. Switching Nexus on freezes them; freezing refuses a missing or
  unfit value by name. While Nexus is on, its settings can't be replaced. A name on both name lists is denied for
  the program's worlds, and no check says so.
- New settings close no room and undo no link; what is asked from then on goes by them.
- Settings handed to `Nexus(...)` after the first are ignored; `configure` and `activate` install them.
- While the Crystallizer records, every Nexus settings object that is frozen goes into the record as switched on, also
  one that Nexus never got.
- `create_rift` asks for the creation token, `get_rift` and `get_rift_by_name` for the access token. Settings can switch
  these three calls off.
- By default a room is static, and all rooms together may link one world: `default`, or the one that Nexus made.
- Five settings, a room's checking mode and its start switch do nothing.
- The cap on rooms (none unless set) counts every open room, active or not. The limit on linked worlds counts different
  worlds over all rooms. A second world is refused without its name; a program's world with a name that isn't allowed is
  refused, and named.

**Rooms**
- Open rooms have different names and ids; an unnamed one gets `nexus_rift_<n>`.
- A room's settings are its kind (static unless set; `dynamic` counts as codegen), the name of its space, and for a
  codegen room whether printed output comes back, and how much (65,536 characters unless set). A settings object makes
  one room. A template is a frozen copy kept by name until Nexus ends or the name is registered again; asking for it
  gives a fresh copy.
- Every link builds the rules of all linked worlds anew; neither a link nor `refresh_runtime_projections()` waits for
  the calls inside. Linking a linked world again keeps one link and one place in the limit.
- `disable_rift_gate` holds new calls until the gate is opened, or refuses them in the `raise` mode; a change of the
  rules of one of the room's worlds opens it too. `close_and_wait_rift` refuses new calls for good, waits up to 30
  seconds unless told otherwise, and leaves the room registered. An unknown id does nothing, or counts 0.
- A call that is inside passes a closed door again, and a room may be ended from inside one of its own calls.
- An ended room's calls raise "has already been cleaned". While a room is removed, new commands and view reads raise
  "RiftGate is closed."; a removal that times out removes nothing and leaves the door shut.
- After a removal that timed out, opening the gate doesn't help: the room takes no new call until it's removed.

**Worlds that Nexus makes**
- Always dynamic, AI-native and open to rooms, with Melder's default settings. In `single` mode, the default, every
  room uses one world under its configured name; in `indexed` mode, several, numbered when a room gives no name; in
  `one_per_workspace`, one for each room, which only that room uses, and which the program can make only by the room's
  id, not ahead of the room.
- A name in use, the program's own worlds included, is refused, and that world stays as it was. A failed making takes
  back the world and its conduit. Makings under way count against the limit.
- Except in the one-per-room mode, a program can make a world ahead of any room, and can make it stay, so that no
  room's end ends it.
- A world ends with its rooms in the default mode when no room is left, and in the one-per-room mode with its room. In
  the `indexed` mode no room's end ends it. `remove` also ends one, but refuses one made to stay or one that an open
  room could reach; it works while Nexus is off.
- The first conduit is lent: when a caller ends it, Nexus makes no other, and the world can't be made again. It is
  looked up by the name `root`; with several roots and none of that name, the call raises.
- A configuration that a program hands in is taken over, and ends with its world or with Nexus. At its own end Nexus
  ends what was written down for its worlds, and only lets go of the worlds.
- In the `indexed` mode a world made without a name takes the next number, also when a world has that name already,
  and then the call raises (core canvas 14). In the other modes it takes the configured name, in one-per-room with the
  room's id, and a second one is refused.

**Methods**
- Nothing under Nexus starts a thread, a timer or a task. Waits: removal and each linked room of a rule change have the
  configured limit, `close_and_wait_rift` its own; a call at a closed door, and a wait for a room's command or engine
  lock, have none; Nexus's own end can wait past its limit (N6).
- Shared values: Nexus's lock guards rooms, names and counts; each room's lock its links and compiled rules; the gate
  counts its threads without a lock. Not promised: that two threads may write one settings object, or make two rooms
  from it.
- Decided in two places: whether a room is free (the gate leaves the caller's own call out, a change of rules counts it,
  #284), a world's summary (core canvas 35), which worlds a room may link (Nexus's names and limit, the world mode, and
  made worlds skipping the name lists), and the kind of a room whose settings the program built itself.
- Commands, views and the code engine take a room's compiled rules through private calls. The name "default" is written
  in three places (#427).
- A room ends its parts, then its settings, taken over from `create_rift`'s caller, its gate, compiled rules, links and
  logger. The Aether ends Nexus: one time limit for the calls in all rooms, then the rooms end, then the rest, the
  logger last; worlds it only lets go of.

**Known differences, finer**
- D62: a link beside other calls can make them raise (N2, N23); two links at once (rooms canvas 1); a change of rules
  opens a door that the program closed (F31, F46; core canvas 2); templates and settings used from two threads (core
  canvas 10, 29); #284, #285.
- D57 and D64: replaced settings (core canvas 6), the viewer's helpers (views canvas 4 and 8), a failed `create_rift`
  cleans the caller's settings (rooms canvas 7), a room ends the logger that it was given (N8), and a failing part
  leaves a teardown half done (by reading). No ticket.
- Settings are recorded as on when frozen (P39; core canvas 26), and refused ones stay installed (N27).
- Nexus writes the descriptions and rules of its made worlds itself, and reads private data of worlds, conduits, Books
  and spells, which the high-level design's list of leaks doesn't have. No ticket.

## Details: Nexus Descriptor And ACL Managers

All recovered, read or run, unless marked. Findings about the rules and the descriptions: F15 to F19, F22 to F27, F30,
F32, F33, F37, F38, F40 to F44 and F51.

**Descriptions**
- One for each world that is set up for rooms: a record of the world, one for each conduit, one for each spell of each
  Book. Nexus hears of such a world from its first conjure, whether Nexus is set up or not.
- A conduit record holds id, root, Book, name, state, policy, linked peers, parent and depth. A spell record holds ids,
  owner conduit, name, spellframe, binding name, permissions, lifetime, and binding details and resolution profile;
  for `profile="detailed"` also class, callable, member and dynamic-access details.
- A caller gets one record, or a copy of a map. A scope that went back to its pool stays published.
- Melder replaces a published description, and never edits it. Not promised: that every value in it is plain, or that it
  is what is live now.

**What the ready-made sets show and allow**
- View `safe` shows the world's description, conduits with name and state, and spells with their binding, resolution
  and metadata sections. `hybrid` adds policy, peers and class and function details; `permissive` also instance members
  and dynamic access. No view rule shows a conduit's parent or depth. A rule about conduits can't name one of them.
- Every ready-made command set opens the world, its conduits and its spells to commands.
- Code `safe` allows no import, and refuses 13 builtins (`open` among them), reflection, dunder names and a run nested
  through `codegen`; one through `command` is accepted (F33). `hybrid` allows imports from 23 roots, refuses 6, and
  refuses the same otherwise. `permissive` allows 37 roots, `full_access` any; neither refuses those builtins,
  reflection, dunder names or nesting.
- `precision` is a layer over a set, not a set: chosen as one it raises a bare `KeyError`. It never turns imports on,
  and cuts import roots to 18, unless the program names its own. Its view rules need every spell published as
  `detailed`; a spell bound later without it shows in open rooms.
- A builtin that the program's own rules allow comes off every refused list, and under `safe` the commit's checks refuse
  such an allow. Import roots that the program names replace the set's list. Rules about which modules a room may create
  narrow one another, the program's own included.

**Changing rules**
- A world's rules start on the `safe` profiles. They can be written before Nexus is on and before the world exists.
- `begin_view_change()` and its two siblings copy what is in force. A draft changes nothing until `commit_change()`,
  which checks it with the other two kinds and installs it; `discard_change()` drops it.
- Choosing another set keeps the draft's own rules and layer. A JSON text replaces the whole draft; what it leaves out
  means `safe`, no layer and no rules. A text that can't be read leaves the draft unusable until it's discarded or
  another is loaded.
- A typed builder from an earlier change writes into a later draft of its kind, and commits or discards the draft that
  is open. The builder is the world's own: a program that ends it can't change that world's rules until the world
  ends.
- A rule with no name takes its operation's name, so a second rule for that operation replaces the first, also an allow
  a deny. The codegen calls for import roots, module roots and builtin names add to lists of their own.
- A whole set goes in kind by kind, view, command, then codegen; a refused kind leaves those before it in force, and
  rooms admit calls in between. A draft that was open then replaces that kind when it's committed. Installing a set
  makes it current, also when asked not to (core canvas 4).
- A change that the checks refuse raises and keeps the draft, whose set and layer can't be changed any more. A commit
  also raises when a room stays busy: the error then says that the rules have changed, and names
  `refresh_runtime_projections()`. Open on #423.
- A set registered under another name is stored without the commit's checks, and no room reads it (#427).
- Each kind of each set keeps its last 15 revisions, and no public call lists them or goes back.
- `get_frame_acl_version()` answers "0.0.1", also after a change.

**Rules that name spells**
- By class name, spellframe, binding name, spell id or index id; names are compared without regard to case. All keys
  given must match, and any other key is refused.
- A rule that names spells must match exactly one spell when a room builds its rules. One that matches none or two is
  accepted while no room has the world linked, and until the world fits it no room can link it; with it linked, the
  commit raises and the rule is in force all the same (N4, N31).
- Once a rule names spells for showing or for commands, only the naming rules decide that: a spell that none allows is
  closed, also one bound later. A deny by name alone closes every spell, and a command deny by name is refused.
- A rule that denies the world's visibility changes nothing, and neither does any rule about a member (#425).

**Programs' own profiles and cleanup**
- A program can register, read, list and remove composed profiles of its own; a name registered again ends the old one.
  Melder applies none by itself. A program can't add a ready-made set.
- A registered profile is taken over, not copied, and ends when replaced, removed, or with Nexus.
- A draft ends when it's discarded, replaced by a JSON text, or with its world or Nexus; a committed draft becomes the
  revision. What Nexus hands out whole, such as a room's compiled rules on request, is the caller's to end.

**Known differences, finer**
- "Takes hold at once": not while a rule doesn't fit the world, nor while Nexus is off (no ticket), nor from inside a
  room (#284). A rules change that can't compile raises but is stored (N12); a finished change's builder writes into a
  later draft (N11).
- A record keeps its values, except a detailed spell's profiles, which are emptied when the spell ends. No ticket.
- Peer ids and policy come out though hidden (#419).
- D62: publishing a world's summary and the end of a world can wait for each other for good (A22), and a read beside a
  refresh can raise `AttributeError` (N23). D57, D64: copies of rule sets aren't all ended (N13), and an ended world's
  description stays (core canvas 20). No ticket.
- The description keeper reads private data of worlds, conduits, Books and spells. No ticket.

## Evidence

Paths are under `src/melder/`. "nc1", "nc2", "ar1", "ar2", "v1" and "v2" are the coverage files `nexus_core_1` to
`views_2` in `coverage/`; "p" is a probe named there. "Probe" alone is a run at d9e5b1b03 for the first draft.
"Check run" is a run of the check in `coverage/check_nexus_core.md`, at 0.2.8438. Lines restored word for word stand
in the patch `466_sort_the_design_docs`.

**Architecture lines**

- Main parts: `nexus/nexus_frame_manager.py:117-147`; `nexus/nexus.py:2179-2205`, `nexus/frame_acl_manager.py:253-288`
  (ar1 p6). Viewer readers: v1 p1.
- Order at the end: `aether/aether.py:345-360`. Publication only for `rift_enabled`:
  `nexus/frame_descriptor_manager.py:222-257`; off unless set: `aether/aetheric_frame/aetheric_frame.py:242-250`; probe.
- One public call returns the world: `nexus/nexus_frame_manager.py:446-483`; nc1 p12.
- Record: `nexus/configuration/nexus_configuration.py:640-711`, `nexus/nexus.py:359-363, 1006-1009, 1030-1036`,
  `crystallizer/crystal_loader_system/restore_engine.py:2010-2060`; nc1 p10. Token line: the Crystallizer entry of
  `src_components_design.md`.
- Names, modes, codegen worlds: `nexus/nexus.py:3473-3536, 3614-3648`, `nexus/rift/rift.py:765-777`.
- Rules outside a room: the access answers are asked only under `nexus/rift/`.
- Rules in no checkpoint: check run, a hidden spell shows again after a save and a load.

**AR Runtime Surface**

- Job: `nexus/nexus.py:3614-3709`, `nexus/nexus_frame_manager.py:604-683`, `nexus/rift/rift_gate/rift_gate.py:317-383`.
- Settings: `nexus/nexus.py:258-269, 844-881, 911-1009`, `nexus/configuration/nexus_configuration.py:344-385, 506-639`.
- Made worlds: `nexus/nexus_frame_manager.py:117-147, 278-444, 518-543, 637-719, 793-810, 927-1096`; nc1 p12;
  nc2 p6, p9, p10; check runs (a one-per-room world made by the room's id, unnamed worlds in each mode). Template
  replaced: `nexus/nexus.py:1138-1142`. Waits: `nexus/nexus.py:3032-3037`; check runs (removal beside an engine run,
  `Nexus.cleanup` beside a script).
- Switched off: `nexus/nexus.py:1259, 1425, 3357-3395`; nc1 p22. Limits and tokens: `nexus/nexus.py:3397-3471,
  3650-3709`; nc1 p01, p13.
- Links: `nexus/rift/rift.py:735-832, 855-969`; nc2 p1 to p3; v1 p3. #274, decision of 2026-11-08, item 7.
- Removal and door: `nexus/nexus.py:1431-1591, 1783-1895`, `nexus/rift/rift_gate/rift_gate.py:249-271, 285-383,
  507-596`; nc2 p4, p12. Registry: `nexus/nexus.py:1236-1286`.
- Switched off, open rooms go on: check run. Uses: the imports under `nexus/`.
- World ends: probe (the room stayed, a read raised); ar2 p15, p20; check run (other worlds still refresh, and a world
  of the name made again repairs the room). No unlink: `nexus/rift/rift.py`. Settings and marks
  with no reader: searched under `nexus/`. Ending Nexus: `nexus/nexus.py:270-281`; nc1 p11.
- Rules change and the gate: `nexus/nexus.py:2933-3103`; nc1 p04, p08.
- Cleanup: `nexus/nexus.py:319-487, 1194-1234`, `nexus/rift/rift.py:303-503`,
  `nexus/rift/rift_space/rift_space.py:277-342`, `nexus/rift/rift_space/codegen_rift_space.py:171-188`.
- Known differences: v1 p2, p12, p17, v2 p1, p12 (listings), ar2 p15, p20 (named spell gone); views canvas 20
  (resolution object); `aether/conduit/conduit.py:747-772` (pooled scope); `utilities/logger/safe_logger.py:143-172`,
  nc2 p8 (logger); `nexus/nexus.py:987-999`, nc1 p20 (activation); `nexus/nexus.py:354-405`, nc1 p21 (teardown);
  `nexus/nexus.py:3340-3347`, `nexus/nexus_frame_manager.py:812-925`, `nexus/frame_descriptor_manager.py:282-340`
  (borders).

**Nexus Descriptor And ACL Managers**

- Rules for any name: `nexus/frame_acl_manager.py:253-288`, `nexus/nexus.py:3345-3347`; ar1 p6, p9, p10.
- `safe` for a new world: `nexus/acl/frame_acl_container.py:1102-1147`. Drafts: `nexus/acl/builder/
  frame_acl_builder.py:526-837`; ar1 p1, p2, p12. Names: `nexus/acl/builder/frame_acl_view_builder.py:592-668`; ar1 p4.
- Naming rules: `nexus/acl/validator/frame_acl_validator.py:716-749`, `nexus/acl/frame_acl_compiler.py:471-579,
  1065-1187`; ar2 p1, p19. Member rules: no reader in the compiler.
- Rules that don't fit and errors of a change: `nexus/acl/frame_acl_container.py:1149-1215, 1380-1407`,
  `nexus/rift/rift.py:786-832`; nc1 p02, p03, p08; ar2 p3.
- Whole sets, names, history: `nexus/acl/frame_acl_container.py:106-160, 437-555`, `nexus/nexus.py:2690-2735`.
- Ready-made sets: `nexus/acl/configurations/profiles/view/safe_profile.py:53-111`; the five code sets and
  `profiles/codegen/stdlib_import_sets.py`; `nexus/acl/frame_acl_compiler.py:343-469`; v2 p4.
- Widening: `nexus/acl/frame_acl_compiler.py:641-765, 976-1023`; ar1 p4, ar2 p6; check runs (named roots beside
  `precision`, a nested run through `command`, conduit and world denies, contradicting rules).
- Records: `nexus/frame_descriptor/frame_descriptor.py:375-479`, `spell_record.py:177-202`,
  `spell_descriptor_payload.py:14-82`; `aether/spellbook/spellbook.py:9999-10023`; v1 p4, p8, p12.
- Wait for each other: `nexus/frame_descriptor_manager.py:283-292` against `aether/aetheric_frame/
  aetheric_frame.py:278-293`, `aether/aether.py:499-505`, `nexus/nexus.py:3335-3341`; nc1 p16, p17.
- Several worlds: `nexus/rift/frame_viewer/view_multiframe.py:767-879, 1865-1905`; v1 p1, v2 p3. Read beside a refresh:
  ar2 p13. Levels: no Spellbook ruleset under `nexus/acl/`. Copies not ended: ar1 p6, p7, p10. Version:
  `nexus/frame_acl_manager.py:127`.
- Composed profiles: `nexus/frame_acl_manager.py:605-635`, `nexus/nexus.py:2093-2177`; ar1 p9, p11.
