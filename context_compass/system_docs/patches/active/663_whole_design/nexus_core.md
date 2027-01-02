# Nexus, the core and its access rules: draft for the whole design (#663)

**Signed off:** Not yet. Lines marked with a decision or a ticket are signed already.

Read at d9e5b1b03, Melder 0.2.8431. The command surface and the code engine of a room are the other half of #688.

## For src_architecture_design.md

### Main parts

- **AR Runtime Surface (Nexus, Rift, RiftSpace)** owns Nexus's settings, the open rooms and the worlds that Nexus
  makes. It gives agents and tools a room on a live world: a Rift is one way in, with one room, and the room is
  static, capability or codegen.
- **Nexus Descriptor And ACL Managers** own what Nexus keeps about each world that is set up for rooms: a
  description of its conduits and spells, and its access rules. From both they say what a room is shown, what its
  commands may use and what its code may do.

### Who may use what

- The program sets Nexus up, writes the rules and opens rooms. Agents and tools work through a room (D51).
- The Aether makes Nexus and ends it. Setting up goes Aether, Crystallizer, MutationResearch, Nexus, then the worlds
  (D39). At the end the worlds go first, and Nexus after them (*recovered*, read).
- Spellbook and Conduit tell Nexus what they hold, for a world that is set up for rooms and for no other
  (*recovered*, read).
- Nexus creates a world through a Spellbook and hands out a conduit, never the world (D44).
- A room reaches only the worlds that it's linked to, through every call (signed, #428 and #615).
- The Crystallizer records Nexus's settings and whether it's on, and builds them again. A record holds no token (#625).

### What holds everywhere

- A room is no sandbox, and no protection against code that means harm (*published*; *recovered*, read).
- A world is open to rooms only when it was set up for them (`rift_enabled`, off unless set) and Nexus's settings
  allow its name (*recovered*, run).
- Access rules bind what is asked of a room. A meld that the program makes itself meets none (*recovered*, read).

### Open questions: nexus_core

1. **Does what a room handed out work after the room ends?** An agent takes the root conduit from a capability room,
   the room is closed, and the conduit still melds. A signed cleanup line says that nothing a room handed out works
   after it ends. *Proposed:* what is out stays usable, the room only releases its own references, and the line says
   so.
2. **What ends when one of a room's worlds ends?** A room is linked to `shop` and `billing`, and `shop` ends. The
   signed line says that a room ends when its world ends (#312). *Proposed:* the room loses `shop`, its place in the
   limit is freed, calls on `shop` say that it ended, and the room goes on.
3. **What does switching Nexus off mean for an open room?** After `deactivate()` no room can be made or linked and
   `remove_rift` is refused, but an open room still reads and fetches. *Proposed:* that stays; removal works while
   off, as `rift.cleanup()` does, and a change of rules reaches the open rooms then too.
4. **What does "a rule laid over a profile only narrows it" cover?** Under `hybrid`, `allow_builtin_names("eval")`
   lets a room's code call `eval`. *Proposed:* the line is about the `precision` layer. The program's own rules may
   widen a profile, one name at a time, and the line says that.
5. **What does a rule do that names a spell which isn't there?** With no room open, a rule that hides `Basket` is
   accepted before `Basket` is bound, and then no room can link the world. With a room open, the commit raises, and
   the rule is in force all the same. *Proposed:* the commit is accepted, rooms open, and the rule applies once the
   spell is there.
6. **Does a world that Nexus made count against the limit of linked worlds?** With the default settings a room links
   the world that Nexus made for it, and then can't link `default`: "Multiple target frames are disabled".
   *Proposed:* it doesn't count, as it already isn't checked against the list of allowed names.

## For src_components_design.md

### Component: AR Runtime Surface (Nexus, Rift, RiftSpace)

- **Signed off:** 2026-12-29, #495 (D79), the line on cleanup, approved with the plan of wave 5 of #497;
  2026-12-30, #428 and #615, the line on research; 2026-12-30, the line on tokens, approved with the plan of its
  repair. The rest of the entry isn't signed yet, but for the lines that name a decision or a ticket.
- **Job:** Gives agents and tools a room on a live world. Nexus holds the settings, the rooms and the worlds that it
  makes; a Rift is one way in, with one room. A room is no sandbox (*published*). It doesn't decide what rules say.
- **Promises:**
  - A room is a container of policies and features, and through them the user decides how tools work with it (D51).
  - The kind of room says how much an agent may change (D52): a static room uses what exists and creates nothing, a
    capability room also creates objects and links, a codegen room runs code too. *Not kept today:* #428.
  - A room is live, static rooms too: what is in a linked world shows in the room and can be used there, under its
    rules, with no refresh by anybody. What has gone leaves the room, and no call fails because it went (signed,
    #428 and #594). Nothing is shown or used before the room's rules have judged it (signed, #428).
  - `rift.cleanup()` does all that `remove_rift` does: it waits for the threads that are inside, up to the
    configured time, and raises when they stay. A world that Nexus made for its rooms ends with its last room. A
    direct cleanup isn't refused (signed, D79).
  - A room's research answers only for versions that a world the room is linked to holds, active or parked. Naming
    another one is refused, and no list gives out its id (signed, #428 and #615).
  - When a room token is required and none is set, every call that needs it is refused, and the error says how to set
    one (signed, 2026-12-30).
  - Several agents may use one room at once; what they do to each other's names is theirs to sort out (#274, D2).
- **What people see:**
  - Importing Melder opens nothing. Until Nexus is configured and switched on, a room call says "Nexus is not
    configured." or "Nexus is disabled.". While it's on, its settings can't be replaced (*recovered*, run).
  - By default a room is static, and all rooms together may link one world, named `default`; anything else is refused
    and named (*recovered*, run). A codegen room needs a dynamic, AI-native world (*recovered*, read).
  - An ended room's calls raise "has already been cleaned" (*recovered*, run); while it's removed, new calls raise
    "RiftGate is closed." (*recovered*, read).
  - A world that ends isn't reported to its rooms, and keeps its place in the limit (*recovered*, run; #312).
  - A world can't be unlinked. Five settings and a room's checking mode change nothing (*recovered*, read).
  - Ending Nexus on its own is allowed, and the error that follows says what to do (signed, #504).
- **Always holds:** one Nexus in a process; one room for each Rift, whose kind never changes. A registered room has
  one way out, which gives back its name, gate and places in the limit together (*recovered*, read; #495).
- **Used by, and uses:** Used by the program, agents, tools, and the Aether, which makes and ends it. Spellbook and
  Conduit publish into it; Crystallizer records its settings. Uses Nexus Descriptor And ACL Managers, Aether,
  Spellbook, Conduit, and through a room's commands Meld, DevOps Control Plane and MutationResearch.
- **Threads** (D62, D63): one Nexus for all threads, with one lock; one room for all its agents; its gate admits each
  thread with one ticket. A removal or a change of rules waits for the calls inside, 30 seconds by default
  (*recovered*, read). *Not kept today:* see Known differences.
- **Cleanup** (D57, D64): each thing releases every reference that it holds, and ends what it owns. Whoever opened a
  room closes it, and its world ends what is left open. A second cleanup does nothing. A room holds its rules and what
  it has handed out; it ends when it's closed or its world ends, and nothing that it handed out works after that
  (signed, #419). *Not kept today:* #312, and a conduit that a room handed out still works. By reading:
  - The Aether ends **Nexus**, which waits for the calls inside all rooms under one time limit, then ends the rooms,
    its settings, room templates, gates and stores, and its logger last. Worlds it only lets go of.
  - Nexus ends **a room and its gate**: calls inside finish; then the room, its settings, gate, compiled rules, links
    and logger. The room ends its workstation (which ends nothing that it holds), commands, memory, events, viewer
    and code runner.
  - **A world that Nexus made** ends with its last room, unless it was made to stay.
- **How we'll know:** each kind of room tries what only a wider one may do. Live: bind and end spells after the link,
  with and without a rule that hides them. Removal, cleanup, research, tokens: their checks in
  `tests_components_design.md`. Cleanup: end each thing above, keep a weak reference to what it held; it's dead.
- **Known differences:**
  - The code that a room is given isn't yet cut to the one spell (#419, #421).
  - Room kinds: #428. A world that ends: #312. Threads: #284, #285, and with no ticket rooms canvas 1 and core
    canvas 10, 14 and 29.
  - D44: one public call of Nexus's keeper of worlds returns the world itself (core canvas 15; no ticket).
  - D57 and D64, no ticket: replaced settings (core canvas 6), the viewer's helpers (views canvas 4 and 8), a failed
    `create_rift` cleans the caller's configuration (rooms canvas 7). A failing part stops a teardown (#485).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** the canvases `nexus.md`, `nexus_core.md`, `nexus_rooms_and_commands.md` and `nexus_views.md` (signed
  2026-12-31). What they say about a room that waits for a refresh is older than #594.
- **Why:** `decisions/INDEX.md`, D2, D44, D51, D52, D57, D64 and D79; #274, #428, #504, #594 and #615. Built in
  Melder 0.2.8367, 0.2.8396, 0.2.8410 and 0.2.8414.

### Component: Nexus Descriptor And ACL Managers

- **Signed off:** 2026-12-29, #423, the first two lines, approved with the plan of wave 5 of #497; 2026-12-30, the
  line on imports, approved with the plan of its repair. The rest isn't signed yet, but for the lines that name a
  decision or a ticket.
- **Job:** Keeps a description of each world that is set up for rooms, and that world's access rules. From both it
  says what a room is shown, what its commands may use and what its code may do. It runs no command.
- **Promises:**
  - A room reads the set of rules called "default" (D45), and a change of the rules takes hold at once, in every
    open room and in every new one (signed, #423).
  - A set of rules that somebody has registered under the name of the world is refused, until a Rift can choose
    its set (#427) (signed, #423).
  - A rule laid over a profile only narrows it. The import roots that a user allows are exactly what room code may
    import; when none is left, nothing may be imported; a refused root stays refused (signed, 2026-12-30).
  - A policy does what its name says, in every call of the room (D51). *Not kept today:* #419, #421, #425, #428.
  - A rule above closes everything below it, and a rule that opens what a higher one closed is refused (D50).
    *Not kept today:* #425.
  - A rule that names one spell hides or closes that spell and no other (signed, #428). *Not kept today:* #428, #590.
    One that allows opens only the spell it matched when set; one that denies closes all it matches (signed, #594).
  - A room can ask what is withheld from it: it learns a name or an id, never what's inside (signed, #428).
  - A conduit that a capability room hands out is a live door: what's melded through it isn't bound by the room's
    rules (signed, #419).
  - A codegen profile limits the Python that room code may run. What it says about conduits and spells doesn't bind
    that code yet (D31, #338).
  - A world with no rules written is read under the `safe` profiles: its conduits and spells show, and commands may
    use them (*recovered*, read).
- **What people see:**
  - A read leaves out what is hidden and says nothing; whoever wants to know asks what is missing (signed, #428).
  - When a rule can't take hold, the call raises and says what to do (signed, #428). *Not kept today:* one that
    doesn't fit the world is accepted while no room is open, and then no room can link it (*recovered*, run).
  - A change that a check refuses raises and keeps the draft. When open rooms can't take a change, the error says so
    and names `refresh_runtime_projections()` (*recovered*, read; #423).
  - A rule with no name is named after what it does, so a second one replaces the first (*recovered*, read).
- **Always holds:**
  - One place decides what a room may see, and every call goes through it (signed, #428). *Not kept today:* #428.
  - A published description is replaced, never edited. It holds plain values and ids, except a class used as a
    spellframe and a spell's own resolution profile (*recovered*, read).
- **Used by, and uses:** Used by AR Runtime Surface, and by Spellbook and Conduit, which publish through Nexus. Uses
  the Aether, to learn how a world is set up, and tells Nexus when rules change. What isn't listed is forbidden.
- **Threads** (D62, D63): one store of descriptions and one of rules, each for all threads with its own lock; one
  draft of a world's rules at a time; compiled rules are read without a lock (*recovered*, read). A published record
  keeps its values after its cleanup, so that a read that meets a removal finishes (signed, #594).
- **Cleanup** (D57, D64): Nexus ends both stores with itself. A second cleanup does nothing. By reading:
  - A world's description owns its published records. When the world ends, it's emptied and kept.
  - A published record is cleaned when replaced or removed, and keeps its values: the one exception to the cleanup
    rule (signed, #594).
  - A world's rules, with an open draft, end with the world or with Nexus. A new world of the name starts from `safe`.
  - A room's compiled rules are the room's: replaced at a link or a change, ended with the room.
  - Profiles that a program registers end when replaced, removed, or with Nexus.
- **How we'll know:** the first three promises: their checks in `tests_components_design.md`. Policies: for each
  rule, ask every view and command for what it closes. Above closes below: hide a world and open one of its spells;
  it's refused. One spell: close one of two; the other still shows. Defaults: no rules written reads as `safe`.
- **Known differences:**
  - #419, #421, #425, #427, #428 and #590.
  - Signed and not built: a rule for source code, on until turned off, and no live object of a hidden spell (#419);
    a member denied in one linked world is denied for every object in the room (#425); the `safe` command profile
    stops attribute writes and dunder members, and keeps method calls (#419).
  - D50 names a level for a Spellbook, and there's none. A rule about a conduit covers every conduit (no ticket).
  - A change of rules doesn't reach every open room: from inside a room (#284), and core canvas 1 (no ticket).
  - A change that raises can be partly or wholly in force; a rule that names a spell which is then cleaned up stops
    new rooms on the world (access rules canvas 11, 12 and 14; no ticket).
  - D57 and D64: an ended world's description stays until Nexus ends (core canvas 20; no ticket).
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63). Nothing else is fixed for this part.
- **Details:** the canvas `nexus_access_rules.md` (signed 2026-12-31); for rules signed and not built, the patches in
  `466_sort_the_design_docs` and `419_room_access_rules`.
- **Why:** `decisions/INDEX.md`, D31, D45 and its note of 2026-12-29, D50 and D51; #419, #423, #428 and #594. Built
  in Melder 0.2.8367, 0.2.8396 and 0.2.8414.

## Evidence

Paths are under `src/melder/`. "Probe" is a small script run at d9e5b1b03 in the session's scratch folder.
One further finding is in the private folder; it is not described here.

**Architecture lines**

- Order at the end: `aether/aether.py:345-360` (worlds, then Crystallizer, MutationResearch, Nexus).
- Publication only for `rift_enabled`: `nexus/frame_descriptor_manager.py:222-257`; off unless set:
  `aether/aetheric_frame/aetheric_frame_configuration.py:1301`. Probe: a link without it is refused.
- Rules outside a room: the access answers are asked only under `nexus/rift/`.

**AR Runtime Surface**

- Off until configured; no new settings while on: `nexus/nexus.py:911-1009, 3357-3395`. Probe: lines 1 to 3.
- Defaults: `nexus/configuration/nexus_configuration.py:374-382`; checks `nexus/nexus.py:3614-3686`. Probe: static
  by default, `shop` refused with "not allowed by Nexus policy".
- Codegen room needs: `nexus/nexus.py:3473-3536`.
- Ended room: probe "Rift has already been cleaned. "; gate: `nexus/rift/rift.py:1453-1479`.
- World ends: probe, after `frame.cleanup()` the room stayed registered, a read raised "FrameDescriptor must expose
  frame_overview", the root "was not found". Rooms canvas, 3.
- No unlink: no such method on `Rift` (rooms canvas, 5).
- Settings that do nothing: a search of `nexus/` outside `configuration/` finds no reader of
  `auto_create_nexus_frames`, `allow_external_rift_registration`, `allow_nested_rift_creation`,
  `allow_target_frame_override`, `default_auto_create_space` or a room's `validation_mode`.
- One way out: `nexus/nexus.py:1431-1526`. One room, fixed kind: `nexus/rift/rift.py` (`space`), room classes.
- Gate wait: `nexus/nexus.py:1372-1591, 2933-3047`. Teardown order: `nexus/nexus.py:319-405`, `rift/rift.py:451-503`,
  `rift/rift_space/rift_space.py:277-342`. Managed worlds: `nexus/nexus_frame_manager.py:117-147, 637-683`.
- Off and open room (question 3): probe, after `deactivate()` a read and a fetch worked, `remove_rift` raised
  "Nexus is disabled.", `rift.cleanup()` worked. Rooms canvas, "The life of a Rift".
- Managed world and the limit (question 6): core canvas, 5 (run there, not again).

**Nexus Descriptor And ACL Managers**

- `safe` for a new world: `nexus/acl/frame_acl_container.py:1102-1147`.
- Draft kept on a refusal, failed refresh message: `nexus/acl/builder/frame_acl_builder.py` as the component map
  gives it (`src_components.md`, "Which set a room reads, and a failed commit"); not read line by line.
- Rule that doesn't fit the world (question 5): probe, with rooms open the commit raised "matched no published
  spells", and a new room raised the same. With no room open: access rules canvas, 11 (run there).
- One rule by name hides every spell (#428): probe, 0 of 2 shown.
- Unnamed rules replace each other: access rules canvas, 17 (run there).
- Records: `nexus/acl/frame_acl_published_access.py:185-294`; exceptions: core canvas, 36 and 37.
- Conduit rules and levels: `nexus/acl/frame_acl_compiler.py:384-469`; no Spellbook ruleset under `nexus/acl/`.
- One spell opened by name: `nexus/acl/frame_acl_compiler.py:471-553`.
- Open room keeps old rules when changed while off: `nexus/nexus.py:2997-2999`; probe, 2 of 2 still shown.
- `eval` under `hybrid` (question 4): access rules canvas, 10 (run there).
