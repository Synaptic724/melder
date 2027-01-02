# MutationResearch: draft for the whole design (#663)

**Signed off:** Not yet (a draft, D102). Lines that name a decision, or are marked *signed*, are signed
already; lines marked *recovered* are not.

## For src_architecture_design.md

### Main parts

- **MutationResearch** keeps a history of versions: what dynamic worlds bound and notched while it was on, and what a
  program declared, in lanes and compositions; a load can bring a saved one. There is one for the whole process, and
  it answers questions about the history (*recovered*, read). It never changes a world (D41).

### Who may use what

- **It may use** the live worlds, only to read where a version is, and the Crystallizer: for code, for what a change
  reaches, and to keep its own record (*recovered*, read).
- **Who may use it:** programs and agents, through `MutationResearch()`, the Aether, a Spellbook or a conduit; rooms,
  through their research commands and frame viewer. A Spellbook tells it what was bound and notched. A load can fill
  it (*recovered*, read).
- **Forbidden:** it binds, notches and runs nothing (D41). No meld reads it, and no other part writes its data
  (*recovered*, read). A program that holds a set can write some of its data directly (*recovered*, read).

### What holds everywhere

- A change that research can't record is finished, and then the call raises (D78).
- MutationResearch answers from what the Crystallizer holds, and never acts (D41).
- Where the code differs from these two today, the component entry says so.
- The Crystallizer keeps research's record. It reaches disk in a checkpoint, and a user who streams changes to their
  own store gets it there too (*recovered*, read).

### Open questions: MutationResearch

1. **What does comparing two versions compare, and when may it say "identical"?** Two classes of one file compare as
   identical, and two versions in two files as one module added and one removed. Without saved text, "structural" and
   "parts" answer identical for changed code; with it, a changed constant is identical by structure.
   *Proposed:* compare the bound class or function itself, never say identical where text was missing, and let
   "structural" compare assignments and every definition of a name.
2. **Can a version be filed in a line of work?** With research on, each new version is filed in the lane "default", and
   a filed version can't be filed again unless the set is wound back to before it. An agent makes the lane
   "try-cache", binds its new class and files it there: refused. A design note of July 2026 calls a lane one object's
   line of versions. *Proposed:* this isn't meant; the agent names the lane for what it binds next, as it names a
   campaign.
3. **Which compositions are current, and what is their history?** "pricing" (version 1) and "billing" (version 2) are
   registered without a lane, both in "default": asked which compositions hold version 1, research names none. A
   composition in "default" also returns nearly every event as its history. *Proposed:* a composition is current until
   a newer one names it as its parent, whatever its lane; its history is the events that name it or its members.
4. **Whose are the campaign label and the staged parents?** Agent A stages two parents. Agent B binds something in
   another world first, and B's version gets A's parents. *Proposed:* both belong to the thread that set them. D2
   (Melder doesn't manage agents) speaks for leaving it; D1 (a structure recorded wrong is a defect) speaks against.
5. **Should a notch make the new version a child of the old one?** Version 2 is staged beside version 1 and notched
   to. Research records the notch as an event, but no parent, and the comparison of compositions pairs versions only
   by parents: it shows one member removed and one added, not one that moved. *Proposed:* a staged version takes the
   active one as its parent, unless somebody staged parents. The other way is to let that comparison read the
   notches.
6. **Code that wasn't saved.** Saving the text of your own files is off by default. Bind a class, then edit its file:
   research shows today's text (marked), and a synthesis uses it without saying so. *Proposed:* a synthesis takes
   saved text only, and refuses without it.
7. **A campaign after a load.** An agent labels "add-tax", binds 300 versions, saves, restarts and loads. The campaign
   view lists only what is in the newest 200 events, though every version keeps the label. *Proposed:* the view reads
   the versions' labels too.
8. **A retired version.** `cleanup_spell` leaves it in the history, but its code is gone, so it can't be shown or
   compared. *Proposed:* it stays like that, and the design says so.

## For src_components_design.md

### Component: MutationResearch

- **Signed off:** 2026-12-29, #402 (D78), the first three promises, approved with the plan of wave 5 of #497. A line
  that names a decision, or is marked signed, is signed by it. The rest isn't signed yet.
- **Job:** it derives, and doesn't act. It answers from what the Crystallizer holds: which version is active, how two of
  them differ, and how far a change reaches. It works in dynamic worlds only (D41). It decides what its history holds,
  and must never bind, notch or run anything. A *version* is a class, function or object as bound (its spell_id);
  a *lane*, a line of work in a *set* (one history); a *composition*, versions kept together (*recovered*, read).
- **Promises:** (the first three are D78's, word for word)
  - When research can't record a bind, a parked bind or a notch, the change is finished, and then the call raises: it
    says what is bound, that research has no record of it, why, and the way out. A window records every bind that
    research can record, and its error names each that it couldn't; a failed check of the window doesn't hide it.
  - A call that would make research fail, such as staging a parent that isn't declared, or joining the lane "default",
    is refused.
  - It holds for research alone. What the Crystallizer and Nexus do when they can't hear of a change is open.
  - Noting a bind costs the same however long the history is. A set keeps past states of its lanes to wind back to, at
    most 64, and a bind or a composition keeps none by itself (signed, #331).
  - While it's on, the set "default" notes each version bound or parked (`bind_inactive`) in a dynamic world, once, and
    each notch. One bound before it was on, or before its world was dynamic, waits for a notch, a new bind or a
    declaration (*recovered*, run).
  - A move between indexes, a transfer, a link and a retirement aren't noted (*recovered*, read).
  - A version stands in at most one lane of a set. A join moves it. A wind back puts it back where it stood, or takes it
    out, and then it can be filed again. The lane "default" is never joined away or archived (*recovered*, run).
  - Only what somebody stages or declares is a parent; a notch sets none. Staged parents and the campaign label are one
    for the process. The label goes on what MutationResearch files and on compositions made through it; parents go to
    the next version it files, by a bind, a notch or `record_world_entry`, and are staged again when handing that one
    to the Crystallizer fails (*recovered*, run).
  - A set can be wound back to a kept state; its events aren't. A version declared later loses its place, though it
    stays live (*recovered*, run).
  - Code, differences between versions, impact (what a change would touch) and drift (files changed since) need the
    Crystallizer on; history and differences between compositions don't (*recovered*, run).
  - It shows saved code when there is any, else today's file, marked so. A synthesis (a candidate text made from two
    versions) and a preview only read text (*recovered*, read). Not promised: that "identical" means equal code
    (*recovered*, run).
  - After each change while research and the Crystallizer are on, the Crystallizer gets each set's lanes, kept states
    and newest 200 events. A restart alone brings none of it back (*recovered*, run).
  - A load that brings research refuses while it's on (D73). A failed load switches it off again, with the research that
    it held before (D73, #517). Into a program where it's off, a load replaces the settings, and every set when the save
    holds sets, without naming what went (*recovered*, run).
- **What people see:** while it's off, binds note nothing and room commands raise, but its own calls still answer and
  declare (*recovered*, run). An unknown set, lane or state raises, and says so (*recovered*, read). Ending it isn't
  switching it off: no new Spellbook can be built afterwards (#504); `deactivate()` switches it off.
- **Always holds:** nothing in it changes a world (D41). No meld reads it. Every set that `create_research_set` makes
  has the lane "default", and a wind back keeps it; a set read back from a record can lack it (*recovered*, run). A
  wind back to an address that isn't kept raises, and still drops the oldest kept state (R15).
- **Threads:** one object for all threads. Each set changes under its own lock, and the root's own values under one
  (*recovered*, read). Changes reach the Crystallizer one at a time, inside the caller's call and with no time limit, so
  a slow store handler of streamed changes holds up every notch and every bind of a new version (*recovered*, run).
- **Cleanup** (D57, D64): it owns its sets, comparison engines, synthesizer and settings, and borrows the Aether and the
  Crystallizer. The Aether ends it after the worlds and the Crystallizer. It ends sets, engines, synthesizer, then
  settings, without waiting for calls under way; later calls raise; `deactivate()` ends nothing (*recovered*, read). A
  lane or record that a caller holds is dead after a wind back or when its set is replaced (*recovered*, run).
- **Used by, and uses:** programs and agents, Spellbooks (to note), a load, rooms (34 research commands in a codegen
  room, the 21 that read in a capability room, none in a static one; set "default" only, and only versions that a
  linked world holds: AR Runtime Surface, #615) and their frame viewer. It uses the Aether, to read the live worlds,
  and the Crystallizer. Nothing else (*recovered*, read).
- **How we'll know:** a check for each promise, among them: noting (none while off), one lane, a wind back, D78's
  refusals, each comparison's verdict, a bind's cost as the history grows (#331), a load that refuses, fails or
  replaces, a slow store handler, reads beside a wind back, and calls after the end.
- **Known differences:** #723 lists the bugs among these; the others have no ticket. F35 and F47 to F49 of
  `bug_report.md` are faults here (#731); so is F55, on comparisons.
  - D78: not every call that makes research fail is refused. After a wind back that takes a staged parent away, new
    binds raise until `clear_staged_ancestry()`, and the way out that the error names fails too. Binds also raise after
    reading in a set without the lane "default", or after a caller ends the set "default", where the way out fails
    too (run).
  - D78, D62: beside a load that replaces the sets, a bind can stop halfway (the Book has the spell, its world doesn't)
    or raise that it has no record, and a notch can leave borrowers on the old version (bind run, notch read).
  - D62: a read that meets a wind back or a load can fail with an internal error (run).
  - D41: which version is active is read from the live worlds, automatic ones too, not from the Crystallizer (run).
  - D1: with the Crystallizer on, activating the settings records research as on, so a world saved before research was
    ever switched on switches it on when loaded (run). With strict uploads, a store that fails during a late bind
    leaves it half done (run).
  - D57: replaced settings aren't ended, nor is what was built from a record when reading it fails partway (read).
  - D59: research reads private data of the Aether and the Crystallizer and works out drift itself; other parts reach it
    through the Aether's private data; the Crystallizer reads a set's saved form; a set hands out live lanes and events,
    whose direct writes skip the record; errors carry only text (read).
  - #331: with changes streamed, each noted bind describes the whole history again (run).
- **Made with:** `principles/information_hiding`, `domain/responsibility_driven`, `contracts/a_package_for_others`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` (research starts no work) and the free-threading
  page of `concurrency`. Patterns: one per process (one history); a list of events that only grows (its order holds);
  ids made from content (equal content, one thing); comparisons that an engine of one's own can be given more of.
- **Details:** the section "Details: MutationResearch" in this draft, and the canvas `mutation_research.md` (a draft).
- **Why:** `decisions/INDEX.md`, D41, D73 and D78; #331, #504 and #517. D78 built in Melder 0.2.8367.

## Details: MutationResearch

**Sets, versions and lanes**

- A program can add sets under new names; an empty or taken name is refused. No call removes one set, but reading a
  record back replaces them all. Research files what it notes in the set "default" only (*recovered*, run).
- What research notes by itself holds no code, author or module version; only a notch that finds a version unfiled
  writes a reason (*recovered*, read).
- Asked where a version is, it looks in every world: active in any wins, else parked, stored (only its code),
  declared only or unknown; a composition reads as "informational" (*recovered*, run).
- A version declared by hand can be any non-empty text: nothing checks that it was ever bound. One version can stand
  in several sets. A set's own calls work before research is switched on and while it is off (*recovered*, run).
- `diff_research`, the code reads, previews, syntheses, `is_composition` and `group_diff_research` know only the
  compositions of "default". A composition of another set is read with the group views, `residency_view` and
  `impact_view`, which take the set's name (*recovered*, run).
- Asked where a version is, research names one world and index: the first that has it active, else the first that
  holds it. The history doesn't say in which world a bind or a notch happened (*recovered*, read).
- A set's events and records stay in memory, without a limit, as long as the set lasts. A set ends its lanes (each its
  records), then its events, its register of who stands where and its kept states (*recovered*, read).
- The lanes, event list and records that a set hands out are its own, with their `cleanup()`; nothing refuses a caller
  who ends one (*recovered*, run).
- A lane has a name of its own and a type: development, experiment (a new lane's), production or test; "default" is
  development. A taken name or an unknown type is refused (*recovered*, read).
- A lane can be anchored on one version of another lane (its ancestry). Anchoring again replaces it, a lane can't be
  anchored on itself, and removing a missing anchor is refused (*recovered*, read).
- A join moves a lane's entries, or with `collapse=True` only its newest, into a receiving lane and finishes the
  joined one. It is clean only when the joined lane is anchored on the receiver's newest entry. Any other join needs
  `force=True`, and so does a join of two types while `lane_type_enforcement` is on: a plain new lane into "default"
  among them (*recovered*, read).
- A finished lane (joined or archived) takes no more work; only a wind back reopens it. A join leaves other lanes
  anchored on the joined one, and a moved version other than the newest shows no join event. A lane can still be
  anchored on a finished lane's version (*recovered*, read).
- The refusal of a divergent join doesn't say that anchoring on the receiver's newest entry again makes it clean. The
  refusal of a second filing names the holding lane by its internal id (*recovered*, read).

**Compositions and events**

- The same members are the same composition, and registering them again is refused. Only the newest composition of
  each lane counts as current (*recovered*, run).
- A composition pins declared versions only, never a composition, and can't be a version's parent. It goes into the
  lane "default" unless a lane is named. Evolving keeps it in its lane (so one in a finished lane can't be evolved)
  and records the one it came from. That isn't one locked step: two callers can evolve one composition, and both new
  ones name it (*recovered*, read).
- A composition filed into a lane becomes its newest entry, so a join into that lane is then no longer clean. Its
  history holds every event of each lane that it or a member stands in: for versions that research noted, nearly
  every event there is (*recovered*, read).
- In a group view, "behind" means only that a member isn't the newest entry of its lane (*recovered*, run).
- Each filing, lane change, notch, composition and wind back made through a set adds one numbered event. Numbers aren't
  reused while the set lives, and no event is edited (*recovered*, read).
- A state is kept before and after each lane change, when one is asked for and when a set is made or read back. The
  oldest drops out, so winding back to the oldest just after a bind can fail. An address that isn't kept raises
  `KeyError` and leaves the lanes as they are; the current state is kept first, so the oldest can drop out
  (*recovered*, run).

**Comparisons**

- "source" compares the text of each recorded module, or a hash of its content when a text is missing (*recovered*,
  read).
- "structural" looks at module docstrings and top-level functions and classes, with bases, decorators, keywords and
  methods. Constants, imports and class attributes aren't compared, and of several definitions of one name only the
  last is, so a property's getter isn't compared beside its setter (*recovered*, run).
- "parts" looks at each module's top-level functions and classes and at the rest of it; of two definitions of one
  name, only the last is compared (*recovered*, run).
- "structural" and "parts" compare only modules with saved text on both sides ("structural" lists a module with text
  on one side as added or removed), so both can answer identical for code that differs (*recovered*, run).
- An engine from `create_diff_engine()` can be given more ways to compare and is the caller's to end.
  `diff_research` and the rooms use these three, and no public call adds one for compositions (*recovered*, read).
- `part_view` looks in the version's own module first and `part_diff` in module-name order, so for one name they can
  show different parts. A preview compares its candidate, as one module, with every module of the version, so the
  version's other modules can show as removed (*recovered*, read).

**Part reads and synthesis**

- Part reads and synthesis find only functions and classes at the top level of a module, not one inside an `if` or a
  `try`; a name defined twice as the same kind counts as its last definition (*recovered*, read).
- A synthesis with nothing selected, or with an unknown or a doubled selection, is refused. Code of either version
  that doesn't parse is answered in `parse_error`, not raised (*recovered*, read). A file saved with a byte-order mark
  reads as not parsing (*recovered*, run). A synthesis doesn't say whether it took saved code or today's file
  (*recovered*, run).
- Not promised: that the composed text runs, or has what the moved parts need (*recovered*, read).
- F47 and F49 of `bug_report.md` are faults in comparisons, part reads and synthesis; one more is held privately.

**Settings, the record and refusals**

- Two settings, both required; `with_defaults()` sets both off. `unrestricted_module_mutations` is read by nothing.
  `lane_type_enforcement` is the join rule above; `set_lane_type_enforcement` changes it for one set, until research
  is switched on again, loads a record or makes a set (*recovered*, read).
- Research is switched on only with activated settings, which can't be replaced while it's on. `activate()` with
  settings that aren't activated is refused and leaves them installed (*recovered*, read).
- With the Crystallizer on, activating settings writes them into the record, installed or not; the next change of
  research writes the installed ones again (*recovered*, read).
- With the Crystallizer on, `activate()` replaces the sets with copies from the record only while research is as new
  (no version, no added set or lane, at most one event), also when it was on already (*recovered*, run).
- After a load, a version whose id changed (its code, or another Python) keeps the old id in the history, and the new
  one is noted apart (*recovered*, run; #556 is open).
- The record can be many times the size of the lanes, because of the kept states. A saved piece (a formation) never
  carries research. A direct write on a handed-out lane or event list is sent with the next change (*recovered*, read).
- After a load, each set has at most its newest 200 events: history, campaign and composition reads show nothing
  older, though versions keep their campaign. A version filed again after a wind back shows twice in a campaign view
  (*recovered*, read).
- A record that is read back is checked: a composition whose id doesn't fit its members, a kept state that doesn't fit
  its address, or events out of order make the read raise, and the live sets stay (*recovered*, read).
- A change made through research that can't be handed to the Crystallizer stays, and the call raises. When it is a
  late bind's note that can't be handed over, the bind stops halfway: the Book has the spell and research has filed
  it, but its world doesn't know it (*recovered*, run).
- What the Crystallizer was handed stays as it was, whatever the sets do later (*recovered*, run).
- A checkpoint that falls due on a bind is written on that thread, and other new binds and notches wait for it
  (*recovered*, read).
- Refused: comparing a version with a composition, previewing or synthesizing a composition, and `impact_view` without
  exactly one of a version and a module (*recovered*, read). `recent_activity_view` gives the newest events of one set,
  oldest of them first (*recovered*, read).
- Ending research drops a failure of a set, an engine or the synthesizer without a note (*recovered*, read). An engine
  of one's own then can't compare two version ids (*recovered*, run).
- Once somebody has ended research on its own, Books that exist bind on without notes, and `MutationResearch()` raises
  that an Aether must be provided (*recovered*, run).
- Not promised: that one answer shows one moment, the wording of errors, the order of lanes in `heads()`, the saved
  form of a set, or that a lane or record stays usable after a wind back or a load (*recovered*, read).

## Evidence

Read at Melder 0.2.8436 on central_features. "MR" is `src/melder/mutation_research/mutation_research.py`, "RS" is
`research_set/research_set.py` beside it; other paths are under `src/melder/`. "Run" is a scratch script of 2027-01-02,
by a coverage reader (mutation_1, mutation_2) or by the editor.

- **Job and uses:** MR 177-292, 1495-1548, 1706-1768, 3978-4027. The package starts no thread or task and has no
  `exec`, `eval`, `compile` or import call (searched).
- **Noting:** `aether/spellbook/spellbook.py` 8455, 8491-8590, 9019-9023 (dynamic worlds only), 4750-4758 (notch); MR
  1242-1376. Run: a notch of an unfiled version wrote "staged" with its reason, then "promoted". Only these three
  Spellbook calls reach research (searched `aether/`).
- **D78 lines:** #402 and #497, the plan of wave 5 that the owner approved. **#331 line:** its decisions of 2026-11-17
  (constant cost per bind; appends keep no state; 64 kept); RS 595-631; `research_set/network_versioner.py` 158-218.
- **Lanes and compositions:** RS 441-503, 1149-1545, 1547-1777, 1973-2399; `research_set/research_lane.py` 608-648,
  753-864; `research_set/residence_registry.py` 141-195; `research_set/grouped_research_node.py` 188-211; MR
  3353-3430, 3560-3648. Run: of two compositions without a lane, the version only in the older one was held by none.
- **Parents and label:** MR 1066-1124, 1161-1316, 1357-1376, 3485-3558. Run: a bind in another world took both
  parents; a lane change carried no label.
- **Events and wind back:** RS 980-1143, 2405-2634; `research_set/research_journal.py` 148-221, 350-479. Run: held
  records are dead after a wind back.
- **Where a version is:** MR 1382-1548. Run: a version of an automatic world reads "active".
- **Need of the Crystallizer:** MR 1895-1920, 1706-1768, 3189-3254 (a comparison of compositions reads the set only).
- **Saved code, previews, synthesis:** MR 2000-2072, 2434-2557, 2766-2829, 2844-2960, 3011-3138;
  `synthesis/structural_synthesizer.py` 160-240, 362-418. Run: a synthesis took the edited file; a text with a
  byte-order mark didn't parse.
- **Comparisons:** `diff/strategies/source_diff_strategy.py` 127-195; `structural_diff_strategy.py` 129-163, 335-394;
  `part_diff_strategy.py` 137-256; `diff/diff_engine.py` 155-265. Run: without saved text, and with a changed getter,
  class attribute, constant and first of two definitions.
- **Record and activate:** MR 646-788; `research_set/research_composition_view.py` 141-197;
  `crystallizer/crystallizer.py` 931-962, 1689-1741; `crystallizer/persistence/persistence_profile.py` 1263-1409 (no
  research in a formation). Run: a second `activate()` replaced the sets; a restart without a load brought nothing.
- **Loads:** `crystallizer/crystal_loader_system/load_collisions.py` 453-469, `restore_engine.py` 957-968, 1844-1983;
  #517. Run: a load dropped the program's own sets. #556: run by melder_0 on 0.2.8414, not run again.
- **Off and ended:** `nexus/rift/command_system/capability_command_system.py` 1148-1170; `spellbook.py` 341-344,
  8529-8531; MR 1242-1316, 4008-4012. Run: its own calls answered while off; after `cleanup()` the next Spellbook
  raised, and old Books bound on.
- **Rooms:** 34 and 21 `research_*` calls in the codegen and capability command systems, none static, none naming a
  set; `nexus/rift/frame_viewer/view_spell.py` 700-783.
- **Threads:** RS 855-893, 2611-2622; MR 3978-4027;
  `crystallizer/asset_management/external_persistence_manager.py` 565. Run: a stuck store handler held another
  world's bind; reads failed beside a wind back; a bind beside a load raised "no record".
- **D78 differences:** RS 2515-2634, 243-306, 2724-2846; MR 964-1031, 1290-1316. Run: after the wind back, binds and
  `record_world_entry` raised and `register_spell` on the set worked; binds raised after a set without its default lane
  was read in, and after a caller ended the default set.
- **Half bind:** `spellbook.py` 8532-8541 (only refusals are caught) and 9019-9029 (research is called before the world
  hears of the spell). For a notch: `spellbook.py` 4750-4758, 8577-8590 and `aether/conduit/conduit.py` 6601-6626 (an
  error takes only the borrowers back). Run: a bind beside `load_recorded_composition` raised `AttributeError`, and a
  stand-in `AttributeError` left the Book with the spell and the world without it.
- **D41, D1, D57:** MR 1495-1548; `mutation_research/mutation_configuration.py` 447-511; `restore_engine.py`
  1881-1947; MR 633-644, 1003-1028; RS 2591-2610, 2801-2838. Run: saved with activated settings only, then loaded:
  research was on.
- **D59 and #331 cost:** MR 268, 1529, 2048-2058; `mutation_configuration.py` 481; `spellbook.py` 8529, 8577;
  `codegen_command_system.py` 1185; `capability_command_system.py` 1163; `view_spell.py` 710, 771;
  `crystallizer/crystals/mutation_research_crystal.py` 190-220, 256-300, 423-440; `research_lane.py` 830-864;
  `research_journal.py` 148-221; `crystallizer/crystal_analysis/preflight/mutation_research_composition_strategy.py`
  149-256; `crystallizer.py` 1730-1733.
- **Cleanup:** MR 294-373, 964-1031; RS 243-306; `research_lane.py` 354-401; `aether/aether.py` 345-356. Run: a caller
  ended "default", and the next bind raised "no record".
- **Other details:** MR 610-735, 829-931, 1603-1677, 1774-1805, 2074-2158, 2903-2910, 3083-3089, 3832-3874; RS
  163-241, 312-323, 325-351, 536-570, 895-926, 1630-1676, 2724-2846; `network_versioner.py` 261-300, 495-517;
  `grouped_research_node.py` 480-487; `mutation_configuration.py` 618-637; `research_set/research_composition_view.py`
  141-235; `crystallizer.py` 1741. Unread setting: searched `src/melder`.
- **Added after the break check:** RS 2578-2581 and run `p_lines.py` (a failed wind back changes the kept states);
  run `p_strict_research.py` (half bind); `p_cost.py` (streamed cost); `p_failed_load.py` (a failed load);
  `probe_emit.py` (parents staged again); `probe_load_composition.py` (a set without "default", all sets replaced).
