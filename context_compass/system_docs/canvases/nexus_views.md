<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: Nexus views

**Signed off:** By the owner, 2026-12-31, by voice (#451): the sheet as it stood at commit 52f60a7fc.

**Out of date since:** #594 (0.2.8396) made a room live. What this sheet says about a room that waits for a
refresh is no longer so, and is still to be corrected.

The seven modules and six classes of story #451, as they are today, at source 0.2.8393. A canvas says what an object
does, why it was built like that, who relies on it, and what looks odd. It changes nothing. What the part has to do
stands in its design patch: `component_design_patch_nexus.md`, in
`system_docs/patches/active/466_sort_the_design_docs/`. Its access rules are signed (2026-12-30). The rest is not.
The viewer is being changed on another branch for #419, which isn't pushed. This sheet doesn't describe that branch.

- **Read by** melder_design_eng (with a subagent) on 2026-12-30, at commit 9260413f2.
  - *Read to their end:* all seven modules. All their code, and every distinct line of their docstrings. A docstring
    line that stands word for word in several places was read once.
  - *Also read:* the places outside the package that name these classes (found by search), the parts of `Rift`,
    `RiftSpace`, the projections and `FrameDescriptor` that they lean on, the test names, the viewer guide, the
    component entry "Rift-Backed Frame Viewer Surface", the design patch, and #419, #421, #425 and #428 with the
    comment lines that name the views.
  - *Not read:* the bodies of the tests, the ACL compiler, most of Nexus, and the closed tickets beyond their
    opening sections.
  - Where a line says "Run", it was run on 2026-12-30 on a copy of this commit, with short scripts that are not kept
    in the project. melder_design_eng then held points 9 and 19
    against the code by reading.
- **A reason** is a decision of the owner with its day, or the fault that something prevents. When nobody knows it
  any more, the sheet says so. A D-number stands in `../design/decisions/INDEX.md`.
- **What looks odd** has a number that never changes, so that a ticket can name it.
- **The words:** a *frame* is one world. A *record* is what a Spellbook publishes to Nexus about a conduit or a
  spell. The *descriptor* holds a frame's records, and changes when the application changes. The *compiled rules*
  are the list of what one room may see, made when the room is linked and when the rules change. A *helper* is a
  `ViewFrame`, `ViewConduit`, `ViewSpell` or `ViewMultiFrame`.
- **Against the overview** (`nexus.md`): it says that the viewer asks the view rules. Several calls don't (2, 15, 16,
  22, 23 here), and a view does not follow what the application adds or ends (9 to 11).

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `FrameViewer` | The one reading surface of a room | 1 to 5 |
| `StaticFrameViewer` | The same, with only the spells that have a live object | 6 to 8 |
| `view_action_hooks` (a module) | Puts the room's gate and hooks around each public call | nothing new |
| `ViewFrame` | One frame, filtered by the room's rules | 9 to 14 |
| `ViewConduit` | The conduits of that frame | 15 |
| `ViewMultiFrame` | Counts and compares records over all frames of the room | 16 to 18 |
| `ViewSpell` | The spells of that frame | 19 to 24 |

**New finds:** 1, 3 to 14, 17 to 21, 24, and a part of 2. **With a ticket:** 15 (#419), 16 (#421), 22 and 23 (#419).
**Decided:** nothing. **Stays like that:** nothing. **Known before, without a ticket:** nothing found.

## The objects

### `FrameViewer`

- **What it does:** It's what `rift.space.frame_viewer` gives. It answers read questions about the frames that the
  room is linked to. Most of its methods make a helper for the call and hand the call on. For example,
  `describe_spell(id, frame_name="ops")` makes a `ViewFrame` and a `ViewSpell`, and asks the second.
- **Why it's like that:**
  - *It keeps no copy of the frame.* It asks the Rift for the current projection on each call (tickets of
    2026-04-19, "persistent" and "projection-backed" viewer). Before, the viewer was a snapshot that was rebuilt.
  - *One viewer for the whole life of a room,* also an empty one (same tickets). It can be handed out before the
    room is linked to anything.
  - *Each call takes a ticket at the Rift's gate, then runs the room's hooks* (#274, 0.2.8301). A removal of the
    room waits for the reads that are running.
  - *A read can meet a replaced projection and raise.* Said in the class text (#274, the owner, 2026-11-08): a frame
    link, or a rule change with the refresh gate off. A retry reads the new one.
  - *A frame-local call needs `frame_name`.* There is no default frame. No record of why was found.
  - *Why one class has about 150 methods that mostly hand on:* the class text says it replaced a profile layer and a
    generic dispatch call. No ticket with a reason was found.
- **Who relies on it:** `RiftSpace`, which makes and ends it. `Rift.get_frame_viewer`. Room code in a codegen room,
  as `viewer`. Agents and tools. It is exported from the package root, with `ViewFrame`, `ViewConduit`, `ViewSpell`
  and `ViewMultiFrame`. The guide `docs/advanced/viewers.md`.
- **How it ends:** It owns its id and its lock. It borrows the Rift and the room's hook factory. `RiftSpace.cleanup`
  calls its `cleanup()` first, after the room's lock is released. It deletes the three fields, and the lock last.
  A second call does nothing. A later call raises `RuntimeError`, also through a helper that was made earlier,
  because each helper's call goes back through the viewer. A `clone()` belongs to whoever made it.
- **What looks odd:**
  1. **59 conduit and spell methods show `frame_name` as optional, and raise without it.** `viewer.list_conduits()`
     and `viewer.describe_spells()` raise "frame_name is required." The signature says `Optional[str] = None`, and
     several texts say that `None` picks the selected frame. There is none. *Run.*
  2. **The same name gives two different answers.** `viewer.list_spells_by_permission` (also existence, spellframe,
     owner and spellbook) returns ids from all records, hidden ones too. `ViewSpell`'s method of that name returns
     links that the room may see. `describe_frame` counts records on the viewer, and counts visible links on a
     `ViewFrame`. That the first ones don't filter is #421. *From reading.*
  3. **Two spell calls aren't on the viewer:** `describe_spell_research` and `describe_spell_source`. All other
     public calls of `ViewSpell` have a counterpart on the viewer, some of which answer differently (2). A tool gets
     these two only through `viewer.get_view_spell(frame_name=...)`. *From reading.*
  4. **Nobody cleans the helpers or the links.** Each call makes a new `ViewFrame`, most make a second helper, and a
     listing makes a new `FrameLink` per visible target. All are cleanable and hold references. No caller in `src`
     cleans them. The texts say that they belong to the caller, also when the caller is the viewer itself. What
     speaks for leaving it: they own nothing that lives on. *From reading.*
  5. **Three private methods are only used by tests:** `_normalize_policy_name`, `_describe_spell_value_groups` and
     `_get_required_conduit_record`. The helpers have their own. *From reading.*

### `StaticFrameViewer`

- **What it does:** The viewer of a static room. Conduits show as in any room. A spell shows only when it has a live
  object now. `many`, `unique_per_spell_space` and managed spells never show.
- **Why it's like that:**
  - *A static room creates nothing* (D52, 2026-12-24). It asks `has_live_creation`, which builds nothing. Trying to
    resolve in order to look would build.
  - *Managed spells count as not live* (2026-10-15), because their objects are lent from a pool.
  - *It asks for the live Aether on each call* (0.2.8352, #496). Before, a room of a new world asked a dead one.
  - *The class is decorated a second time* (0.2.8355, #420). Its own `clone` and `list_spell_source_ids_for_frame`
    had passed the gate and the hooks by.
- **Who relies on it:** `RiftSpace`, for a room of the static kind.
- **How it ends:** It has no field of its own. It ends like `FrameViewer`. For each helper it builds a filtered copy
  of the compiled rules, see 8.
- **What looks odd:**
  6. **"Not built yet" looks like "hidden".** In a static room where nothing was melded, `describe_missing_surface`
     names both spells under `hidden_spell_source_ids`, with no hidden section. No rule hides them. So a tool can't
     tell a rule from an object that doesn't exist yet. By reading, a `get` for one says "not found". *Run.*
  7. **Only the owner conduit is asked whether an object is live.** A `unique_per_conduit` spell that was melded in
     a lesser conduit doesn't show. It shows as soon as the root has melded it too. *Run.*
  8. **Each helper gets a new `CompiledFrameACLAccessSurface` that nobody ends.** It is a cleanable object with its
     own lock. It also fixes which spells were live at that moment: a held `ViewFrame` doesn't follow a later meld
     or purge, while a new call does. *From reading.*

### `view_action_hooks` (the module)

- **What it does:** `decorate_public_view_actions` wraps each public method of a class, so that the call runs inside
  `_entered_view_action`. It skips names that begin with `_`, properties and `cleanup`. `noop_action_scope` is the
  empty hook scope for a viewer without a room.
- **Why it's like that:** The views have many public methods, and a room's hooks (ticket of 2026-04-25) and later the
  Rift's gate (#274) have to hold for all of them. One decorator does that. It only reaches the methods of its own
  class, which #420 showed.
- **Who relies on it:** `FrameViewer`, `StaticFrameViewer`, `ViewFrame`, `ViewConduit`, `ViewSpell`,
  `ViewMultiFrame`.
- **How it ends:** It holds nothing. The mark `__view_action_wrapped__` keeps a method from being wrapped twice.
- **What looks odd:** Nothing new. Public calls nest, and the room runs its hooks only for the outer one. The count
  for that is per room and not per thread, which is #285.

### `ViewFrame`

- **What it does:** One frame as the room may see it. It turns the records and the compiled rules into `FrameLink`
  entries: the frame, the visible conduits, the visible spells. All its lists and summaries come from those links.
- **Why it's like that:**
  - *`frame_name` in its methods is a check, not a choice.* The helper is bound to one frame, and another name
    raises.
  - *A rule can close the frame's entry, a conduit, a spell or a section of a payload.* Whoever asks what is missing
    gets names and ids, never contents (published, "What you cannot see", Advanced 15).
  - *It raises when a compiled id has no record,* so that a wrong list isn't passed off as the frame. See 9.
- **Who relies on it:** `FrameViewer` makes it. `ViewConduit` and `ViewSpell` borrow it and reach into its private
  methods.
- **How it ends:** It owns its lock. It borrows the descriptor, the rule configuration, the compiled rules and the
  hook factory. `cleanup()` deletes them and then the lock; a second call does nothing. A later call raises. In
  `src`, nobody calls it (4). The Rift ends the compiled rules when it replaces a projection, also while a helper
  still holds them.
- **Known faults that reach this object:** #425, `deny_frame_visibility`, `deny_member_name` and
  `deny_member_pattern` hide nothing. #428, the other open points about rooms.
- **What looks odd:**
  9. **When a conduit or a spell of the frame ends, the views of the frame stop working.** A second root is linked
      **Changed in 0.2.8396 (#594): rooms are live, so this no longer happens.** The text above is how it was at 0.2.8393.
     with the room and then cleaned up. `list_targets`, `list_spells` and `list_conduits` now raise "Missing
     ConduitRecord for compiled conduit id". `cleanup_spell` in a capability room does the same, with "Missing
     SpellRecord". The record is gone at once, and the compiled rules still name it. It lasts until
     `refresh_runtime_projections()`, a rule change or another link. A static room skips a missing spell, and fails
     in the same way for a conduit. No test with this name and no ticket for it were found. *Run.*
  10. **What is published after the room was linked doesn't show.** A spell bound later, or a new lesser conduit,
      isn't in any helper's list until a refresh. `viewer.count_spell_records` and `count_conduit_records` count it
      already. So "3 spells" and a list of 2 come from the same viewer. *Run.*
      **Changed in 0.2.8396 (#594): rooms are live, so this no longer happens.** The text above is how it was at 0.2.8393.
  11. **A held helper isn't a stable picture.** `get_view_frame` says to hold it for one consistent view. After a
      rule change, the held `ViewFrame` and `ViewSpell` raise "CompiledFrameACLAccessSurface has already been
      cleaned." The descriptor under it isn't a snapshot either, so 9 reaches a held helper too. *Run.*
  12. **A frame id that doesn't exist is "visible".** `explain_target_access(source_kind="frame",
      source_id="nothing")` returns `target_exists: False`, `visible: True`, `reason: "visible"`, and the frame's
      field names. For a conduit, such an id gives `visible: False`. *Run.*
  13. **The rule configuration is held and never read.** `FrameViewer` looks it up for each helper, `__init__`
      stores it, `cleanup()` deletes it. No method uses it. *From reading.*
  14. **The cost grows with the square of the number of spells.** Each read of `spell_records_by_key` or
      `conduit_records_by_id` copies the whole map, and the helpers read it once per item. `describe_spells` also
      builds all links again for each spell. It took 0.02 s for 102 spells, 0.33 s for 402 and 1.34 s for 802.
      `list_targets` stayed at a few milliseconds. *Run.*

### `ViewConduit`

- **What it does:** The visible conduits of one frame: their payload, root, peers, owned spells, comparisons.
- **Why it's like that:**
  - *It returns links and descriptions, never a conduit,* so that looking can't become acting (class text).
  - *A peer list is cut to the peers that the room may see* (method text). `compare_conduits` compares the recorded
    peers without that cut, and its text says so.
- **Who relies on it:** `FrameViewer`.
- **How it ends:** It owns its lock and borrows its `ViewFrame`. `cleanup()` deletes both. It doesn't clean the
  `ViewFrame`, and nobody else does (4).
- **What looks odd:**
  15. **A rule that hides peers or policy holds in some calls only.** With `deny_conduit_peer_links()` and
      `deny_conduit_policy()`, `describe_conduit_topology` gives no peers. `list_peer_conduit_ids` still gives the
      peer's id, and `list_conduits_by_policy("default")` still finds both conduits. By reading, relationships,
      crosswalk and comparison use the record the same way. Known: recorded on #419 on 2026-12-30. *Run.*

### `ViewMultiFrame`

- **What it does:** Answers over all frames of the room from the records: names, ids, counts, groupings and
  comparisons. It doesn't use the compiled rules.
- **Why it's like that:** A question over several frames shouldn't need any frame's runtime, so the widest view is
  the shallowest one (class text). That it doesn't filter breaks what the design now says (D51, #421).
- **Who relies on it:** `FrameViewer`, whose host methods hand on to it.
- **How it ends:** It borrows the viewer and owns nothing. `cleanup()` drops the reference, without a lock. In `src`,
  nobody calls it (4). After the viewer has ended, its calls raise.
- **What looks odd:**
  16. **Hidden spells and conduits come out of it:** ids, names, permissions, existence, owners and counts. Some
      facade texts call these results "visibility-filtered". This is #421, run there by melder_0. *From reading.*
  17. **The mismatch reports don't do what their longer texts say.** The text of
      `describe_spellbook_permission_mismatches` says that it shows the same spell with different permissions in
      different books. The code groups by book, and reports a book whose spells differ. So one book with a `create`
      spell and a `read` spell is reported. One class bound in two ways in two books isn't. The existence report is
      built the same way. *From reading.*
  18. **`describe_frames_inventory` asks `describe_frame` six times for each frame,** once for each value of a row.
      Each time copies the records, and the values of one row can come from different moments. *From reading.*

### `ViewSpell`

- **What it does:** The visible spells of one frame: identity, origin, binding, payload sections, searches, groups,
  relationships, and research and source from MutationResearch.
- **Why it's like that:**
  - *Sections are filtered by the compiled rules,* and a section that wasn't published is left out rather than shown
    empty. `describe_spell_missing_sections` tells the two apart.
  - *Research is looked at without starting it* (ticket of 2026-07-11, per the component entry). A read of a spell
    never fails because research is off.
  - *Relationships show only when both ends are visible* (method text).
- **Who relies on it:** `FrameViewer`.
- **How it ends:** It owns its lock and borrows its `ViewFrame`. `cleanup()` sets the reference to `None` and keeps
  the lock, see 24. Nobody calls it in `src` (4).
- **What looks odd:**
  19. **`describe_spell` gives a class profile as nothing but the class's name.** For a spell bound with
      `profile="detailed"`, `payload["class_profile"]` and `payload["callable_profile"]` are the string
      `"Detailed"`. `describe_spell_class_profile` gives the full map. The cause: the shared clean-up of values turns
      any object with a text field `name` into that text. `describe_spell_detail` and `describe_spell_payload`
      carry the same string. *Run.*
  20. **The resolution section is the record's own object, not a copy.** `payload["resolution_payload"]` is a
      `SpellResolutionProfile`, the same object on each call, with a `cleanup()` that a reader can call. So
      `requirement_count` is always `None`, because it expects a map. The class texts say that no runtime object
      comes out of a view. Calling its `cleanup()` didn't break a later meld. *Run.*
  21. **`find_spell_by_binding_name` also finds spells without a binding name.** It compares the display name, which
      falls back to the spell name. `find_spell_by_binding_name("Plain")` returns `Plain`, while
      `list_visible_binding_names` is empty. *Run.*
  22. **`describe_spell_source` asks no view rule.** #419, run there by melder_0. *From reading.*
  23. **A visible spell leads to hidden ones.** `describe_spell_index` returns the ids of all versions, also hidden
      ones, and `describe_spell_crosswalk` returns the peers of the owner conduit from the record. Recorded on #419.
      What speaks for leaving a part of it: the design lets a room learn an id. *From reading.*
  24. **Its cleanup differs from its sister's.** `ViewConduit` deletes its reference and its lock. `ViewSpell` sets
      the reference to `None` and keeps the lock, and no text says who needs the `None`. *From reading.*

## The life of a view

This table is as of 0.2.8393. Since 0.2.8396 (#594) a room is live: what is added or ended shows at the next read, and
no refresh is needed. Not read again for this sheet.

The room is linked to a frame. Then:

| What happens | A new call on the viewer | A helper held from before |
| --- | --- | --- |
| A spell or conduit is added | Lists don't show it; record counts do (10) | The same |
| A root ends | Raises until a refresh (9) | Raises |
| A spell is cleaned up | Raises; a static room leaves it out (9) | The same |
| The rules change | Shows the new rules | Raises "already been cleaned" (11) |
| `refresh_runtime_projections()` | Shows what is there now | Raises, as after a rule change |
| The room is closed | Raises | Raises |

Run on 2026-12-30. Not run: a held helper after a conduit is added, and a held helper in a static room.

**Still to work out,** by the team:

- Whether a view has to follow what the application adds and ends, or only what a refresh gives (9, 10, 11). The
  design patch says that Spellbook tells Nexus what has changed. It doesn't say when a room's view changes. No
  ticket yet.
