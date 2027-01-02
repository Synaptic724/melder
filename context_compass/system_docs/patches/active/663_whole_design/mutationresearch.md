# MutationResearch: draft for the whole design (#663)

**Signed off:** Not yet. Lines marked with a decision or a ticket are signed already.

## For src_architecture_design.md

### Main parts

- **MutationResearch** keeps the history of the versions that dynamic worlds have had while it was on: which versions
  came in, which belong together, and what differs between them. It answers questions about them. There is one for the
  whole process (*recovered*, read). It never changes a world (D41).

### Who may use what

- **It may use** the live worlds, only to read which version is active or parked, and the Crystallizer: for code, for
  what a change reaches, and as the place where its own record is kept (*recovered*, read).
- **Who may use it:** programs and agents, through the Aether, a Spellbook or a conduit. Rooms, through their research
  commands. A Spellbook tells it what was bound and notched. A load of a saved record fills it (*recovered*, read).
- **Forbidden:** it binds, notches and runs nothing (D41). No meld reads it, and nothing else writes its data
  (*recovered*, read).

### What holds everywhere

- A change that research can't record is finished, and then the call raises (D78).
- MutationResearch answers from what the Crystallizer holds, and never acts (D41).

### Open questions: MutationResearch

1. **Can a version be filed in a line of work?** With research on, each new version is filed in the lane "default", and
   a filed version can't be filed again. An agent makes the lane "try-cache", binds its new class and files it there:
   refused. The design note of July calls a lane one object's line of versions. *Proposed:* this isn't meant. The agent
   names the lane for what it binds next, as it names a campaign today.
2. **Whose are the campaign label and the staged parents?** Agent A stages two parents. Agent B binds something in
   another world first, and B's version gets A's parents. *Proposed:* both belong to the thread that set them.
3. **Old code that wasn't saved.** Saving the text of your own files is off by default. Bind a class, then edit its
   file: research shows the new text as the old version's code (marked), and a synthesis splices today's text without
   saying so. *Proposed:* a synthesis takes saved text only, as a comparison does, and refuses without it.
4. **What does comparing two versions compare?** Two classes of one file compare as "identical". Two versions in two
   files compare as one module added and one removed, with no lines. *Proposed:* it compares the bound class or function
   itself.
5. **Does research know which version followed which?** Version 2 is staged beside version 1 and notched to. Research
   records no parent, so two compositions that differ by that step show one member removed and one added, and not one
   that moved. *Proposed:* a staged version takes the active one as its parent, unless somebody staged parents.
6. **A retired version.** `cleanup_spell` leaves it in the history, but its code is gone, so it can't be shown or
   compared. *Proposed:* it stays like that, and the design says so.

## For src_components_design.md

### Component: MutationResearch

- **Signed off:** 2026-12-29, #402 (D78), the lines below, approved with the plan of wave 5 of #497. The rest of the
  entry isn't signed yet.
- **Job:** it derives, and doesn't act. It answers from what the Crystallizer holds: which version is active, how two of
  them differ, and how far a change reaches. It works in dynamic worlds only (D41). A *version* is a class, function or
  object as bound, known by its spell_id. A *lane* is a named line of work in a *set*, one separate history.
- **Promises:** (the first three are D78's, word for word)
  - When research can't record a bind, a parked bind or a notch, the change is finished, and then the call raises: it
    says what is bound, that research has no record of it, why, and the way out. A window records every bind that
    research can record, and its error names each that it couldn't; a failed check of the window doesn't hide it.
  - A call that would make research fail, such as staging a parent that isn't declared, or joining the lane "default",
    is refused.
  - It holds for research alone. What the Crystallizer and Nexus do when they can't hear of a change is open.
  - While it's on, the set "default" notes each version bound or parked (`bind_inactive`) in a dynamic world, once, and
    each notch. What was bound before, or before the conjure that made its world dynamic, isn't noted (*recovered*, run)
    until a notch selects it (*recovered*, read).
  - A record holds no code, and what research notes by itself names no author and no reason (*recovered*, read).
    Retiring a spell writes nothing: its version stays listed (*recovered*, run).
  - A version stands in one lane of a set, and only joining or winding back moves it. The lane "default" is never joined
    away or archived, so what research noted by itself stays there (*recovered*, run).
  - A *composition* is a list of versions that belong together. Equal members make the same one; a changed list is a new
    one that names the one before (*recovered*, read).
  - Parents are only what somebody stages or declares: a notch names none. Staged parents and the campaign (a label) are
    one for the process: the label goes on all that is noted until cleared, and the parents go to the next new version
    that anybody binds (*recovered*, run).
  - A set can be wound back to how its lanes stood, one of the last 64 states. Its list of events isn't wound back. A
    version declared later loses its place, though it stays live (*recovered*, run).
  - It says where a version is: active, parked, stored (only its code), declared only, or unknown. Code, differences,
    impact (what a change would touch) and drift (files changed since) need the Crystallizer on; history doesn't
    (*recovered*, run).
  - It shows saved code when there is any, else today's file, marked so. Lines are compared from saved code only, and
    modules are paired by name (*recovered*, run). A preview and a synthesis (named functions or classes of one version
    spliced into another's code) only read text, and run nothing (*recovered*, read).
  - After each change, the Crystallizer gets the whole arrangement and the last 200 events of each set, on disk only
    with a checkpoint. `activate()` takes that back only while nothing is declared (*recovered*, read).
  - A load that brings research refuses while it's on (D73). A failed load switches it off again, with the research that
    it held before (D73, #517).
- **What people see:** while it's off, binds note nothing and room commands raise. An unknown set, lane or state raises,
  and says so (*recovered*, read). Ending it isn't switching it off: no new Spellbook can be built afterwards (#504);
  `deactivate()` switches it off. One of its two required settings, `unrestricted_module_mutations`, is read by nothing
  (*recovered*, read).
- **Always holds:** nothing in it changes a world (D41). No meld reads it. Every set has the lane "default". Only
  research writes its data (*recovered*, read).
- **Threads:** one object for all threads, with its own locks; records go to the Crystallizer one at a time
  (*recovered*, read). Asking where a version is, while its set is wound back, can fail with an internal error
  (*recovered*, run).
- **Cleanup** (D57, D64): it owns its sets, its comparers and the settings it was given, and borrows the Aether and the
  Crystallizer. The Aether ends it after the worlds and the Crystallizer, and a call afterwards raises. `deactivate()`
  ends nothing. A lane that a caller holds is dead after a wind back, a set after a load. Replaced settings aren't ended
  (*recovered*, read).
- **Used by, and uses:** used by programs and agents, by Spellbooks (to note), by a load, and by rooms (34 research
  commands in a codegen room, the 21 that read in a capability room, none in a static one; set "default" only). It uses
  the live worlds, to read, and the Crystallizer. Nothing else (*recovered*, read).
- **How we'll know:** *noting:* bind, park and notch, one record each, none while off. *One place:* filing a noted
  version again is refused. *Stamps:* the next bind takes the parents. *Wind back:* a live version has no place.
  *Without the Crystallizer:* code raises, history answers. *D78:* a refused record keeps the change and raises. *D73:*
  a load refuses while it's on. *Cleanup:* calls raise afterwards.
- **Known differences:** none for these lines. D41 says it answers which version is active from what the Crystallizer
  holds; the live world answers that today (no ticket).
- **Made with:** `principles/information_hiding`, `domain/responsibility_driven`, `contracts/a_package_for_others`,
  `deployment/modular_monolith`; the free-threading page of `concurrency`. Patterns: one per process (one history); an
  event list that only grows (its order holds); ids made from content (equal content, one thing); comparisons that can
  be added to.
- **Details:** the canvas `mutation_research.md`, a draft.
- **Why:** `decisions/INDEX.md`, D78. Built in Melder 0.2.8367.

## Evidence

Read at fe92047fd. "Probe" means a scratch script run from the repository root on 2027-01-02. Root = the research
module `src/melder/mutation_research/mutation_research.py`; set = `research_set/research_set.py` beside it.

- **Uses:** root `_locate_live_membership` 1495-1548, `_resolve_diff_material` 1706-1768, `_emit_research_composition`
  3978-4027. No other writer: a search of `src/melder` for the package found the three callers only (Spellbook, the room
  command systems, the restore engine).
- **Noting:** `aether/spellbook/spellbook.py` 8491-8591 and its calls at 4755 (notch), 8455 (parked), 9023 (bind, only
  in a dynamic posture). Probe `early.py`: early and before-conjure binds not declared, later one declared. Catch-up:
  root 1357-1369.
- **Record fields:** `spellbook.py` 8533 passes only id and staged; set `record_world_entry` 1779-1906. Retiring: probe
  `edges.py` case 4 (no journal entry, reads "declared_only"); `more.py` (its code then raises KeyError).
- **One place:** probe `edges.py` cases 6 and 7; set `join` 2197-2202, `archive` 2385-2389.
- **Compositions:** `research_set/grouped_research_node.py` 188-211; set 1503-1517, 1660-1668.
- **Stamps:** root 1286-1316. Probe `edges.py` case 3: a bind in another world took both parents.
- **Wind back:** set `restore_network` 2515-2634; `network_versioner` ring of 64. Probe `edges.py` case 5.
- **Where, and what needs the Crystallizer:** root 1467-1476, 1895-1920; probe `edges.py` case 10.
- **Saved code:** root `_resolve_module_source` 2000-2072, `_resolve_diff_material` 1749-1760; strategies pair by module
  name. Probe `example.py`, without and with saved text. `edges.py` case 2 (one file: "identical").
- **Synthesis:** root 3011-3138; probe `views.py` case 3 (spliced the edited file, result names no origin). Nothing run:
  `synthesis/structural_synthesizer.py` and root `_analyze_candidate` use the parser only.
- **Parents:** probe `parents.py` (no parent after a notch; group diff moved 0, added 1, removed 1).
- **Saved record:** set `TWIN_JOURNAL_WINDOW`; `research_composition_view.py`; root `activate` 646-712 and
  `_registry_is_untouched` 737-762. Loads: `crystallizer/crystal_loader_system/restore_engine.py` 1844-1980,
  `load_collisions.py` 465.
- **A load keeps old ids after the code changed:** #556, run by melder_0 on 0.2.8414; not run again.
- **Rooms:** 34 and 21 `research_*` definitions in the codegen and capability command systems, none in the static one;
  every one uses the set "default". What a room may name: `command_system.py` 2351-2373.
- **Ending it alone:** probe `ended.py`: the next Spellbook raises "MutationResearch has been cleaned".
- **Threads:** probe `race.py`, three runs, each an AttributeError from `residency_view` beside `restore_network`.
- **Cleanup:** root `cleanup` 294-373; `aether/aether.py` 345-356; root `configure` 643 (replaces without ending).
- **Unread setting:** a search of `src/melder` for `unrestricted_module_mutations` finds the configuration only.
