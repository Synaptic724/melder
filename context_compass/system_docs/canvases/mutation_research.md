<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: MutationResearch

**Signed off:** Not yet. This is a draft.

The 21 modules and 24 classes of story #447, as they are today, at source 0.2.8431. A canvas says what an object does,
why it was built like that, who relies on it, and what looks odd. It changes nothing, and it promises nothing. The
design draft is `../patches/active/663_whole_design/mutationresearch.md`.

- **Read by** a helper of melder_architect on 2027-01-02, at commit fe92047fd: the code of all 21 modules (docstrings
  read where a reason was needed). Of the callers, only the places that note a bind or a notch, the load, and part of
  the rooms' research commands. Of the tests, only their names. *Run* means a scratch script run that day.
- **A reason** is a decision (`../design/decisions/INDEX.md`), a ticket, or a design note of July 2026 that isn't in
  the repository, called "the July note" below.
- **What looks odd** has a number that never changes, so that a ticket can name it.

## What this is for

MutationResearch is a logbook of the versions of your spells. While it's on, it writes down each version that is bound,
and each switch from one version to another. You can add your own notes: lines of work, lists of versions that belong
together, and labels. It answers questions: where is a version now, what differs between two, what would a change
touch. It never changes your program. It keeps no code itself, and asks the Crystallizer, which records a world, for it.

## The words

| Word | What it means here |
| --- | --- |
| **version** | One class, function or object as it was bound. The same code bound the same way is the same version |
| **spell_id** | The long text that names a version. It's computed from what was bound |
| **set** | One whole logbook. There is always one called "default" |
| **lane** | A named line of work inside a set. It's a list of versions, oldest first. There is always one "default" |
| **event** | One line of "what happened": bound, parked, switched to, joined and so on. The code calls the list a
journal |
| **composition** | A list of versions that belong together, such as "the pricing subsystem". It runs nothing |
| **campaign** | A label, such as "add-tax", put on everything that's noted while it's set |
| **parked** | A version that is in the world but isn't the one a meld gets |
| **impact** | What else imports or uses a version's code, so what a change would touch |
| **drift** | A file that has changed since Melder read it |

## How you use it

Two files, `pricing.py` and `pricing_tax.py`, each hold a class `PriceRule`. The second adds a quarter. *Run.*

```python
settings = md.CrystallizerConfiguration().with_defaults()
settings.with_user_source_root_paths((Path(__file__).parent,))
settings.with_retain_user_sources(True)          # off unless you ask
settings.activate()
md.Crystallizer().activate(settings)

research = md.MutationResearch()
research.activate(research.create_configuration().with_defaults().activate())

book = md.Spellbook()
conduit = book.conjure(dynamic=True)
v1 = conduit.bind(spell=pricing.PriceRule, existence="unique")
index = book.find_spell_by_spell_id(v1).spell_index

research.set_active_campaign("add-tax")
v2 = conduit.bind_inactive(spell=pricing_tax.PriceRule, spell_index=index, existence="unique")
conduit.notch_spell(spell_index=index, spell_id=v2)

for row in research.recent_activity_view()["entries"]:
    print(row["sequence"], row["act"], row["campaign"])
print(research.residency_view(v1)["runtime"], research.residency_view(v2)["runtime"])
result = research.diff_research(v1, v2)["result"]
print(result["added_modules"], result["removed_modules"])
print(*research.part_diff(v1, v2, "PriceRule")["unified_diff"], sep="\n")
radius = research.impact_view(spell_id=v1)
print(radius["affected_modules"], len(radius["affected_spells"]))
```

```text
1 registered None
2 staged add-tax
3 promoted add-tax
parked active
['pricing_tax'] ['pricing']
--- left/PriceRule
+++ right/PriceRule
@@ -1,3 +1,3 @@
 class PriceRule:
     def total(self, net: int) -> int:
-        return net
+        return net + net // 4
['pricing'] 1
```

`diff_research` compares files, so it only says that one file came and one went (6). `part_diff` finds the class in
each and shows the line. Without `with_retain_user_sources(True)`, `part_diff` finds nothing to compare (7).

## The story of one trip

1. `conduit.bind(...)` registers the spell. The Crystallizer, when it's on, records the code.
2. For a dynamic world, the Spellbook asks the Aether's `MutationResearch` whether it's on, and only then tells it.
3. `MutationResearch` takes the campaign label and any staged parents, and clears the parents.
4. The default `ResearchSet` checks that the version isn't filed yet. It makes a `ResearchNode`, has the
   `ResidenceRegistry` reserve it for lane "default", appends it to that `ResearchLane`, and adds a `TransitionEntry`
   ("registered") to the `ResearchJournal`.
5. The set lets go of its lock and tells the root. The root hands the Crystallizer a record that holds a
   `ResearchCompositionView`: pointers into the lists, copied out only when somebody reads the record. So noting a
   bind doesn't copy the history (#331).
6. Later, `diff_research(v1, v2)` asks the Crystallizer for the saved code of both, and a `DiffEngine` compares it.
7. `residency_view(v1)` reads the lane from the set, looks through every live world for the version, asks the
   Crystallizer whether it has the code, and lists the compositions that name it.

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `MutationResearch` | The one front door, for the whole process | 4, 5, 12, 13, 15, 18 |
| `MutationResearchConfiguration`, `...Builder` | Its two settings | 14, 17 |
| `ResearchSet` | One logbook: lanes, events, who is where, undo | 1, 3, 10, 11 |
| `ResearchLane`, `LaneState`, `LaneType` | A line of work | 1, 3, 16 |
| `ResearchNode` | One version's card | 5, 9 |
| `GroupedResearchNode` | One composition's card | 2 |
| `ResidenceRegistry` | Which lane holds which version | 1 |
| `ResearchJournal`, `TransitionEntry`, `TransitionAct` | What happened, in order | 12 |
| `NetworkVersioner` | The last 64 arrangements, to wind back to | 10 |
| `ResearchCompositionView` | A cheap copy of everything, for the saved record | nothing |
| `DiffEngine`, `DiffStrategy` and its three kinds | Compare the code of two versions | 6, 7 |
| `GroupDiffEngine`, `GroupDiffStrategy`, `MemberDiffStrategy` | Compare two compositions | 5 |
| `StructuralSynthesizer` | Cuts functions and classes out of code, and pastes them | 8 |

**New finds:** 1, 2, 3, 5, 6, 8, 9, 11, 17, 18. **With a ticket:** 12 (#641), 13 (#306), 15 (#556).
**Known before, without a ticket:** 4, 7, 10, 14, 16.

## The objects

### `MutationResearch`

- **What it does:** Holds the sets. Takes the reports of binds and notches. Answers the questions, by joining the sets
  with the live worlds and with the Crystallizer's saved code. Holds the campaign label and the staged parents. Sends
  its whole record to the Crystallizer after each change.
- **Why it's like that:**
  - *It derives and never acts* (D41). It can't bind, notch or run anything, so a mistake in it can't change a world.
  - *It notes only while it's on.* `activate()` doesn't look at what is bound already. A version from before gets its
    card when a notch selects it.
  - *The card says nothing about "active".* Where a version is gets asked when you ask, so the card can't go stale
    (the July note).
  - *A record it can't write doesn't stop a bind* (D78). The bind ends, and then the call raises. Before, one bad
    staged parent stopped every later bind of everybody (#402).
- **Who relies on it:** Spellbooks (to report). The rooms' research commands: 34 in a codegen room, the 21 that read
  in a capability room, none in a static one. A load of a saved world. Programs and agents.
- **How it ends:** The Aether makes it and ends it, after the worlds and the Crystallizer. It ends its sets, its two
  comparers, its synthesizer and the settings it was given. It only borrows the Aether and the Crystallizer. A call
  afterwards raises. `deactivate()` is the off switch, and keeps everything. `cleanup()` on its own isn't an off
  switch: afterwards no new Spellbook can be built (#504, decided 2026-12-28; *run*).
- **What looks odd:**
  4. **The campaign label and the staged parents are one for the whole process.** Agent A stages two parents for its
     next version. Agent B binds an unrelated class in another world first. B's card gets A's parents, and A's has
     none. Parents are only given once. For leaving it: Melder doesn't manage agents (D2). *Run.*
  5. **Research doesn't know which version followed which.** In the example, `v2`'s card has no parent, though it was
     staged beside `v1` and notched to. Only the event list says that. So comparing a composition of `v1` with one of
     `v2` shows one member removed and one added, and not one that moved. *Run.*
  15. **After a load, the history keeps the old ids of code that changed.** The new code is added as a new version.
      The load doesn't rewrite the history, which is right for changed code (#556, parked; *run* by melder_0).
  18. **D41 says "which version is active" is answered from what the Crystallizer holds.** It's answered from the live
      worlds. The Crystallizer only says whether it has the code. *From reading.*

### `MutationResearchConfiguration` and `MutationResearchConfigurationBuilder`

- **What they do:** Hold two yes-or-no settings. `lane_type_enforcement`: joining lanes of two types needs `force`.
  `unrestricted_module_mutations`: see 14. Both must be set. The builder makes one settings object and hands it over
  once.
- **Why:** Settings are activated first, and then research, as for the other services. The second setting dates from
  the first scaffold, May 2026, as a safety switch for changing modules. I found nothing that was built behind it.
- **Who relies on it:** `activate()`, and a load, which builds it again from the record.
- **How they end:** The root ends the settings it holds. The builder ends itself when it hands its object over.
- **What looks odd:**
  14. **`unrestricted_module_mutations` must be set, and nothing reads it.** Setting it to `True` changes nothing.
      *From reading.* It's also on the design's list of what doesn't match.
  17. **Settings that a later `configure` replaces aren't ended.** They're only let go (D57, D64 want an end).
      *From reading.*

### `ResearchSet`

- **What it does:** One logbook. It owns its lanes, its event list, the register of who is where, and 64 earlier
  arrangements. All changes go through it: declare a version, make a lane, anchor one lane on a version of another
  ("this line started there"), join a lane into another, archive a lane, wind the arrangement back.
- **Why it's like that:**
  - *Drawn from git, and on purpose not git* (the July note). No merge and no rebase: to combine two versions you
    write a third and bind it. To go back, you notch.
  - *A join is clean only when nothing happened in the receiving lane since.* Otherwise it asks for `force`.
  - *Winding back changes who is where, and never the event list* (the July note), so the mistake stays visible.
- **Who relies on it:** the root, the rooms (set "default" only), a load.
- **How it ends:** The root ends it: lanes, events, register, undo copies. A set you still hold after a load is dead.
- **What looks odd:**
  1. **What research notes by itself goes into lane "default" and can't leave it.** Make a lane "try-cache", bind your
     new class, then file it there: refused, it's filed already. "default" can't be joined into another lane. So a
     line of work only holds compositions, and versions that research never noted by itself, such as one bound while
     it was off, declared by hand. The July note calls a lane "one object's line of versions". *Run.*
  3. **A lane anchored in "default" soon can't join cleanly.** "default" gets every bind of every world, so its newest
     entry moves on with the next bind of anybody. *From reading.*
  10. **Winding back can leave a live version without a place.** Keep a state, bind a class, wind back: the card is
      gone, the class still melds, and research says "not declared, active". The event list still names it. A later
      notch to it would declare it again. *Run*; the last sentence *from reading*.
  11. **Asking where a version is, while its set is wound back, can fail with an internal error.** Four threads asked
      `residency_view` while one wound back: `AttributeError`, in three runs of three. A load swaps sets the same
      way. No ticket. *Run.*

### `ResearchLane`, `LaneState`, `LaneType`

- **What they do:** A lane is an ordered list of cards. `LaneState`: open, joined or archived; the last two are final.
  `LaneType`: development, experiment (the usual one), production or test. It's a label.
- **Why:** *Lane names stay free, the type is the word a rule can use* (2026-07-11). *A joined or archived lane takes
  no more work*, and "default" is never archived, so there is always a place to note a bind.
- **Who relies on them:** the set, and everybody who reads a walk. A set hands out the live lane object.
- **How they end:** The set ends its lanes, and a lane ends its cards. Winding back ends the old lane objects, so one
  you kept is dead.
- **What looks odd:**
  16. **`clear_anchor` is public on a lane, though it's meant for the set.** Called directly, it removes the anchor and
      writes no event. Every other change of a lane is private. *From reading.*

### `ResearchNode`

- **What it does:** One version's card: spell_id, parents, who, why, campaign, when, and notes. It never changes.
- **Why:** *It holds no code* (the July note): the Crystallizer keeps the code under the same id, so nothing is stored
  twice.
- **Who relies on it:** walks, histories, comparisons of compositions (through the parents).
- **How it ends:** With its lane.
- **What looks odd:**
  9. **A retired version stays listed, and its code is gone.** After `cleanup_spell`, research says "declared only",
     and `source_view` raises `KeyError`. You can't look at, or compare with, what you retired. *Run.*

### `GroupedResearchNode`

- **What it does:** One composition's card: the members, the composition it came from, who, why, when. Its id comes
  from its members, so the same list is the same composition. It runs nothing and gates nothing.
- **Why:** *A card of its own, not an extra field on a version's card* (2026-07-11). Most reads accept its id too, and
  answer for each member (2026-07-12).
- **Who relies on it:** the group reads, `impact_view` (which compositions a change touches).
- **How it ends:** With its lane.
- **What looks odd:**
  2. **"Behind" means little for versions in "default".** A member is "behind" when it isn't the newest entry of its
     lane. In "default" the newest entry is whatever was filed last, by anybody. Group the two newest versions: both
     read as behind, because the composition itself is now newest. *Run.*

### `ResidenceRegistry`

- **What it does:** A table from version to lane. A version is in one lane of a set, or none.
- **Why:** *The same code bound again is the same version*, and the refusal to file it twice tells you where it is
  already (the July note).
- **Who relies on it:** the set, for every lookup.
- **How it ends:** With its set, or when a wind back installs another one.
- **What looks odd:** 1.

### `ResearchJournal`, `TransitionEntry`, `TransitionAct`

- **What they do:** The list of events, one event, and the eleven kinds of event. Events are numbered, and only added.
- **Why:** *No number is used twice while the set lives.* The saved record keeps the last 200 events, so it stays
  small; an older one is only in an older checkpoint. There is no "rolled back" kind, on purpose (the July note).
- **Who relies on it:** history, campaign and composition reads, and `recent_activity_view`.
- **How they end:** With the set.
- **What looks odd:**
  12. **What research notes by itself has no name and no reason on it.** Who bound it and why isn't passed in. #641
      is for that. *From reading.*
  13. **Not everything that changes is noted.** Moving a version to another index, handing a spell to another owner,
      links, and retiring leave no event (#306). *From reading.*

### `NetworkVersioner`

- **What it does:** Keeps up to 64 copies of the arrangement, each named by a hash of its content.
- **Why:** *A mistake damages the arrangement, not the versions* (the July note). A copy is only made when somebody is
  about to change the arrangement, not on each bind (#331).
- **Who relies on it:** `restore_network`.
- **How it ends:** With its set.
- **What looks odd:** 10.

### `ResearchCompositionView`

- **What it does:** Points at the append-only lists with their lengths at one moment, and builds the full copy when it's
  first read.
- **Why:** *So that a bind doesn't copy the whole history* (#331).
- **Who relies on it:** the Crystallizer's record of research, and through it checkpoints and loads.
- **How it ends:** The record ends it once it has built the copy, or when the record is ended.
- **What looks odd:** nothing.

### `DiffEngine`, `DiffStrategy`, `SourceDiffStrategy`, `StructuralDiffStrategy`, `PartDiffStrategy`

- **What they do:** The engine fetches two versions' code and hands it to a way of comparing. "source": changed lines.
  "structural": which functions, classes and methods came, went or changed. "parts": the text of each changed
  function and class. A `DiffStrategy` is the shape a new way has to have.
- **Why:** *More ways can be added without changing the engine.* *Only saved code is compared*: today's file would be
  the same on both sides, and lie about both (2026-07-11).
- **Who relies on them:** `diff_research`, `preview_candidate`, the rooms. `create_diff_engine()` gives you your own.
- **How they end:** The root ends the engine it made, and an engine ends its ways. One from `create_diff_engine()` is
  yours to end.
- **What looks odd:**
  6. **Versions are compared file by file, paired by name.** Two versions in `pricing.py` and `pricing_tax.py` read as
     one file removed and one added, with no lines. Two different classes in one file read as "identical". *Run.*
  7. **Saving the code of your own files is off by default.** Then, after you edit a file, `source_view(v1)` shows
     today's text, marked "live disk, drifted", and a comparison has only fingerprints. For leaving it: code can be
     large or private. *Run.*

### `GroupDiffEngine`, `GroupDiffStrategy`, `MemberDiffStrategy`

- **What they do:** The same shape for two compositions. "members": added, removed, unchanged, and "moved" (the same
  thing at another version).
- **Why:** *"Moved" needs a real parent link between the two versions.* Sharing a lane isn't enough, because "default"
  holds everything.
- **Who relies on them:** `group_diff_research`, and `diff_research` when both ids are compositions.
- **How they end:** As above.
- **What looks odd:** 5: without parents, nothing is ever "moved".

### `StructuralSynthesizer`

- **What it does:** Reads code without running it. It lists the top-level functions and classes, takes one out, and
  splices named ones of one version into the code of another. The result is text for you to run and bind yourself.
- **Why:** *Combining two versions is writing a third* (the July note). Nothing is imported or run (*from reading*).
- **Who relies on it:** `part_view`, `parts_view`, `part_diff`, `synthesize_candidate`.
- **How it ends:** The root ends it.
- **What looks odd:**
  8. **Without saved code, a synthesis splices today's file, and says nothing about it.** I edited the base file after
     binding, and the result was built from the edit. The answer names no source. It moves functions and classes only,
     so an import the moved part needs stays behind. *Run*; the imports *from reading*.

## The life of a version

| What happens | What research notes | Where `residency_view` says it is |
| --- | --- | --- |
| Bound before research is on, or before the dynamic conjure | nothing | active, not declared |
| `bind` in a dynamic world | card in "default", event "registered" | active |
| `bind_inactive` | card in "default", event "staged" | parked |
| `notch_spell` to it | event "promoted" | active; the other one parked |
| Bound again after `cleanup_spell` | nothing, it has its card | active |
| `cleanup_spell` | nothing | declared only; its code is gone |
| Wound back to before it | event "restored" | as the world has it, not declared |

A lane goes from open to joined or to archived, and stays there. Only winding back brings an earlier arrangement back.

## What the owner added

Nothing yet.

## Questions for the owner

1. **Should a new version be able to go into a line of work?** You make the lane "try-cache" and bind your new class;
   today it lands in "default" for good (1). *I'd say yes:* you name the lane for what you bind next, the way you name
   a campaign today.
2. **Should the campaign label and staged parents belong to one thread?** Today agent B's bind can take agent A's
   parents (4). *I'd say yes,* to the thread that set them.
3. **Should a synthesis refuse when the code wasn't saved?** Today it splices the file as it is now, without a word
   (8). *I'd say yes,* as comparing already uses saved code only.
4. **What should comparing two versions compare?** Today the files (6). *I'd say the bound class or function,* with the
   file comparison as another choice.
5. **Should a staged version count as a child of the active one?** Today research records no link (5). *I'd say yes,*
   unless you staged parents yourself.
