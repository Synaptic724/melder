<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: the Crystallizer, recording and analysis

**Signed off:** Not yet. This is a draft.

The 47 modules and 50 classes of story #445, as they are today, at source 0.2.8431. The story lists 45 and 48:
`RecordedPathRule` and `ModuleFinder` are newer. A canvas says what an object does, why it was built like that, who
relies on it, and what looks odd. It changes nothing. Saving to disk and loading are story #446, in
`crystallizer_loading.md`. A few lines of this part's design are signed (`../design/src_components_design.md`,
"Component: Crystallizer"). The rest isn't written yet (#613).

- **Read by** a helper of melder_architect on 2027-01-02, at commit d9e5b1b03: the code of every module of the area
  to its end, the docstrings where a reason was needed, the places in the core that report to it, and the tickets.
  "Run" means a script that ran that day, on Windows.
- **A reason** is a decision of the owner with its number (`../design/decisions/INDEX.md`), a ticket, or what the
  code's own docstring says. When nobody knows it, the sheet says so.
- **What looks odd** has a number that never changes, so that a ticket can name it.
- **The words:**
  - a *note* (the code says *crystal* or *twin*): a copy, in plain values, of one thing that exists;
  - *to emit*: to hand a note to the recorder;
  - the *record*: all notes of one *profile*. A profile is a named set of notes;
  - a *checkpoint*: a copy of the record at one moment, held in memory until it is flushed;
  - *the walk*: following a class's `import` lines to find every module that it needs;
  - *custody*: whose a module is: yours, an installed package's, Melder's in-memory one, or something else;
  - a *synthetic module*: a Python module built from text in memory, with no file.

## What this is for

The Crystallizer is Melder's recorder. While it is on, the parts of Melder tell it what they have just done: a class
was bound, a conduit was made, a link was cut. It keeps that as notes, and for each bound class it also notes which
Python files the class needs. Later the notes can be saved, checked, and used to build the same world again. It never
looks around by itself: it writes down what it is told. This sheet covers writing the notes and asking them questions.

## How you use it

Run. `shop/orders.py` holds the class `OrderBook` and imports `shop/pricing.py`.

```python
from pathlib import Path

import melder as md
from shop.orders import OrderBook

recorder = md.Crystallizer()
policy = md.CrystallizerConfigurationBuilder().with_defaults()
policy.with_user_source_root_paths((Path(__file__).parent,))     # the folder that holds your code
recorder.activate(policy.activate())                             # switch recording on, before any bind

settings = md.SpellbookConfiguration("shop").with_defaults().finalize()
book = md.Spellbook(aetheric_frame="shop", configuration=settings)
book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
book.bind(spell=OrderBook, existence="unique", permissions="create")
book.conjure(name="root")

record = recorder.describe_profile()
print({name: count for name, count in record.items() if name.endswith("_count") and count})
print(recorder.analyze_impact(module_name="shop.pricing")["affected_modules"])
checkpoint_id = recorder.create_checkpoint(description="after start")
print(recorder.analyze_checkpoint(checkpoint_id)["verdict"])
```

It prints:

```
{'frame_count': 1, 'spellbook_count': 1, 'conduit_count': 1, 'spell_index_count': 1, 'spell_crystal_count': 1}
['shop.orders', 'shop.pricing']
clean
```

## The story of one trip

1. `md.Crystallizer()` returns the one recorder of the process. The `Aether` made it at import. It is off.
2. The builder makes a `CrystallizerConfiguration`. Its `activate()` freezes it and hands it out.
3. `recorder.activate(...)` checks the settings, gets a logger, takes the checkpoint interval and limit, and writes
   its first note: its own settings. If the `Aether`'s configuration was made final before, that is noted too.
4. `bind`: the Spellbook asks whether the recorder is on and the world is dynamic. If so, it asks for a
   `SpellCrystal`. A `CrystalAnalyzer` walks the imports of `OrderBook`'s module. For each module a custody strategy
   says whose it is. Your modules are read and their `import` lines followed. Nothing is loaded for this. The note is
   filed, and after it a `SpellIndexCrystal` (which versions the index has).
5. `conjure` files the notes of the Spellbook, the frame and the conduit.
6. A later change writes the note of that thing again: the new one replaces the old one. A removal takes it out.
7. `create_checkpoint` copies the whole record as plain data and returns an id.
8. `analyze_impact("shop.pricing")` builds an `ImpactEngine` from the recorded class notes, follows the imports
   backwards, answers, and cleans it.
9. `analyze_checkpoint` runs eleven checks over the checkpoint and gives a verdict: clean, warnings or blockers.

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `Crystallizer` | Takes the notes and answers questions about them | 1 to 6 |
| `CrystallizerConfiguration`, its builder | The settings of recording | 7 |
| The note classes, `RecordedUnitState` | One kind of note for each kind of thing | nothing |
| `SpellCrystal` | The note of one bound version and the modules it needs | 8 |
| `CrystalAnalyzer`, `CrystalAnalysisResult` | The walk over the imports, and what it found | 9, 10 |
| Five custody strategies | Say whose a module is | under 7 |
| Four fact strategies and their two bases | Take facts out of one module's text | nothing |
| `ModuleFinder` and two caches | Find a module without loading it; remember answers | nothing |
| `ImpactEngine` | What does a change to one module reach | nothing |
| `PersistenceAnalyzer` and its eleven checks | Would a saved record load | 11, 12 |
| `ConduitHierarchy`, `RecordedPathRule` | Order of nested conduits; which saved paths may be opened | nothing |
| `SyntheticModule`, its loader and finder | A module that lives only in memory | 13, 14 |

**New finds:** 1 to 5, 7, 9 to 14. **With a ticket:** 6 (#300), 8 (#567). 13 belongs to what #347 looks into.

## The objects

### `Crystallizer`

- **What it does:** The one recorder of the process. Parts of Melder call its `emit...` methods; each does nothing
  while it is off. It keeps profiles (`default` is always there; a new one becomes the active one), makes checkpoints
  and answers questions. Record, files and loading belong to three objects that it owns (#446).
- **Why it's like that:**
  - *It is told, and never looks* (its docstring; D38). So a program with recording off runs as if it weren't there.
  - *Dynamic worlds only* (D28). An automatic world records nothing.
  - *No clock thread* (its docstring). The interval is checked each time a note comes in.
- **Who relies on it:** Spellbook, Conduit, ConduitWard, ConduitCluster, AethericFrame, the configurations, Nexus,
  MutationResearch (it reads class notes and asks `analyze_impact`), and programs and agents.
- **How it ends:** The `Aether` cleans it. It cleans its loader, then its file side, then the record, then the
  configuration it was given, and the logger last. Calls afterwards raise. By reading: a second `configure()` drops
  the first configuration without cleaning it, and `cleanup()` leaves the process-wide caches and the synthetic
  modules as they are.
- **What looks odd:**
  1. **Recording that starts late misses what is there, and nothing says so.** Bind `OrderBook`, switch recording on,
     conjure. The record has the frame, book and conduit, but no class. The check says "clean". A load in a new
     process says "complete" and builds a world without `OrderBook`. The README says to switch on first. *Run.*
  2. **What happens while recording is off stays wrong.** `deactivate()`, `cleanup_spell(...)`, `activate()`: the
     record still holds the removed class. The next checkpoint brings it back. *Run.*
  3. **A new profile starts empty, also in a running world.** After `create_profile("second")` one late bind records
     the class and its index, and no book. The check says blocker: "owning spellbook ... is not in this bundle".
     *Run.*
  4. **An automatic checkpoint needs a change after the interval.** With an interval of 1 minute: bind, conjure,
     wait 61 seconds: no checkpoint. One more bind: one checkpoint. So a world that is built at start and left alone
     is never saved by itself. Nothing saves at exit either (by reading). *Run.*
  5. **The live copy to a database misses the class notes and all removals.** `with_stream_emissions(True)` says that
     every emission is sent. Bind, conjure, `cleanup_spell`: four rows arrive (index, book, frame, conduit), no class
     note and no removal. Only `emit()` sends; the other `emit...` methods don't. *Run.*
  6. **Recording can change how Melder runs.** A dynamic conjure is refused when a bind came before the Spellbook's
     configuration was final (D38). With `remove_inactive_synthmodules`, parking a synthetic class takes its module
     out of `sys.modules`. Other texts say that recording changes nothing (#300, open). *From reading.*

### `CrystallizerConfiguration` and `CrystallizerConfigurationBuilder`

- **What it does:** Holds the settings. With defaults: your source folders (the working directory), keep no source
  text, an automatic checkpoint interval of 60 minutes, keep 100 checkpoints, don't write automatic ones to disk,
  don't walk into installed packages. Also the restore settings (#446). The builder sets the same, hands the
  configuration out once and cleans itself.
- **Why it's like that:**
  - *Source text is off by default:* it can be sensitive or large (its docstring).
  - *Installed packages aren't walked into,* to save file reading (a comment in the code, 2026-07-19). Their name
    and version are noted.
  - *A Python environment inside your project is never your code* (0.2.8302, #327).
  - *A saved configuration is loaded directly*, so that it comes back as recorded (D29).
- **Who relies on it:** `Crystallizer.activate`, the walk, the checkpoint limit, the loader.
- **How it ends:** After `configure`, the `Crystallizer` owns it and cleans it. An unused builder cleans the
  configuration it still holds.
- **What looks odd:**
  7. **Your code outside the source folders counts as "something else", and nothing warns.** The class's module is
     listed, its imports aren't followed, and no file hash is taken. So drift is never seen, and
     `analyze_impact("shop.pricing")` answers "unknown module". A program started from another folder gets this,
     because the default folder is the working directory. *Run.*

### The note classes

Each takes plain values, returns copies from `describe()`, and deletes its fields in `cleanup()`. No live object goes
in, so a note can be written to a file and keeps nothing alive. A hook or a logger can't be written down, so the note
only says that it was there. A Nexus token is never noted, only that one was set (signed). Checkpoints, the loader and
the checks rely on them.

| Class | What it holds | Written |
| --- | --- | --- |
| `AetherCrystal` | Process-wide settings, such as how spell ids are kept apart | when final, on logger changes |
| `CrystallizerCrystal` | The recorder's own settings | at `activate`, before each checkpoint |
| `AethericFrameCrystal` | The settings of one frame | when they are made final |
| `SpellbookCrystal` | A book's settings and the names of its hooks | at conjure, on hook changes |
| `ConduitCrystal` | A conduit: book, name, policy, links it made, parent chain | conjure, named lesser, links |
| `ContractCrystal` | What two conduits lend each other | at link and lending changes |
| `ClusterCrystal` | Members, leader, what is shared | at cluster changes |
| `SpellIndexCrystal` | The versions of an index, the active one, classes it has answered for | at every index change |
| `NexusCrystal` | Whether Nexus is configured and on, and its settings | at Nexus configuration |
| `MutationResearchCrystal` | Research settings and lanes; built when first read (#331) | at research events |
| `RecordedUnitState` | "enabled", "disabled" or "CLEANED" for Nexus and research | at their switches |

The record keeps one note for each thing. A new one replaces and cleans the old one. The profile owns them and cleans
them when they are removed or the profile is cleared.

### `SpellCrystal`

- **What it does:** The note of one bound version. How it was bound: names, spellframe, existence, permissions,
  whether Melder may build it, lending rule, disposal order, managed settings, and a hash of how it is bound. Where
  it lives: module, path, class name. The result of the walk. And a mark: a class or function can be imported again
  ("hydratable"); a method, lambda or object needs your program to supply it ("replay_required").
- **Why it's like that:** The id is the code (D6); the binding hash shows that only the binding changed (record
  4.3.0). It keeps the walk's result, not the walker (its docstring).
- **Who relies on it:** checkpoints, the loader, the checks, `ImpactEngine`, MutationResearch.
- **How it ends:** The profile owns it. It cleans its result first, then its fields. It never touches the class.
- **To know (by reading):** It holds absolute file paths of this computer. `get_spell_crystal` hands out the note
  itself, not a copy: the next write of that version cleans it, so fetch it again each time.
- **What looks odd:**
  8. **A cached function (`functools.cache`) isn't built again at a load.** Its wrapper isn't a plain function, so it
     is noted as a callable object (#567: plan signed, not built). *From reading.*

### `CrystalAnalyzer` and `CrystalAnalysisResult`

- **What it does:** One analyzer per class note. It starts at the class's module, asks the custody strategies whose
  each module is, reads the ones that count, and follows every `import` line, also inside functions and under
  `if TYPE_CHECKING:`. The result holds: the modules by kind, their paths, who imports whom, a load order, hashes of
  your files, the public names of each, installed packages with version, and what couldn't be read. Source text is
  kept for synthetic modules, and for yours when the setting is on.
- **Why it's like that:** Recording loads no module (D80, built in 0.2.8366): loading one could end the program or
  leave two threads waiting for each other (#537).
- **Who relies on it:** `SpellCrystal`.
- **How it ends:** The analyzer cleans its strategies right after the walk. The note owns the result.
- **What looks odd:**
  9. **What the walk couldn't read reaches no report.** A class imports a module with a syntax error inside a method.
     The note lists the error. No check reads that list, and the verdict is "clean". *Run.*
  10. **`analyze_payload` has no caller in Melder,** only tests. *From reading.*

### The custody strategies

Asked in this order; the first that says yes wins. There are several because each kind of module is treated its own
way: read or not, hashed or not. All end with the analyzer. None looks odd beyond 7.

| Class | Takes | Reads it? |
| --- | --- | --- |
| `SyntheticCustodyStrategy` | A `SyntheticModule` | its own text, which the note keeps |
| `UserSourceCustodyStrategy` | A file under your folders, not in an environment | yes, and hashes it |
| `SitePackageCustodyStrategy` | A file of an installed package | only if the setting is on; notes version |
| `BinaryUnknownCustodyStrategy` | The rest: built in, Python's own, compiled, your files outside | no |
| `SourceCustodyStrategy` | The base of the four | |

### The fact strategies

The walk parses a file once and shows each part to each of them. Each cleans only itself.

| Class | Does |
| --- | --- |
| `CrystalFactStrategy`, `FactContext` | The base, and what one module's pass carries |
| `ImportStatementStrategy` | `import x` |
| `FromImportStatementStrategy` | `from x import y`, and whether `y` is a module of its own |
| `ExportSurfaceStrategy` | The public names of a module; MutationResearch reads them |
| `DependencyViewStrategy` | The load order; an import circle is noted as a walk error |

### `ModuleFinder`, `ModuleAnswerCache`, `PhysicalSourceCache`

- **What they do:** `ModuleFinder` finds a module's file as `import` would, and loads nothing. `ModuleAnswerCache`
  remembers what earlier walks found. `PhysicalSourceCache` remembers a file's hash by its time and size.
- **Why:** Every bind walked the whole graph again; one configure with recording on took 11 minutes (#327, #331).
  A loaded module's answer is dropped when it is reloaded, an unloaded one's when its file or the search path changes.
- **Who relies on them:** the walk, the drift check, the impact question.
- **How they end:** They belong to the process. `ModuleFinder` holds nothing. The two caches have a size limit and
  are only emptied by tests. The analyzer keeps a third one like them, of the `import` lines it has parsed.

### `ImpactEngine`

- **What it does:** Which classes are reached when this module changes? It walks the noted imports backwards. Asked
  nothing, it compares each noted file hash with the file now: unchanged, drifted, absent, unreadable, not checked.
- **Why it's like that:** MutationResearch answers from what the Crystallizer holds (D41).
- **Who relies on it:** `analyze_impact`, and through it MutationResearch.
- **How it ends:** Made from the class notes for one question, and cleaned by the call that made it.

### `PersistenceAnalyzer` and the checks

- **What it does:** Runs eleven checks over a checkpoint or a saved formation and counts blockers, warnings and infos.
  It changes nothing. A load runs the same checks first and refuses on a blocker (by reading).
- **Why it's like that:** so that a program can ask before it loads, with the same questions as the load.
- **Who relies on it:** `analyze_formation`, `analyze_checkpoint`, the loader.

| Check (each ends in `Strategy`) | Looks at | Worst |
| --- | --- | --- |
| `Hydration` | Can each class be built: its book, its module, the started program's class | blocker |
| `SyntheticSourceIntegrity`, `UserSourceIntegrity` | Does saved text match its saved hash | blocker |
| `ConduitHierarchy` | Are the chains of nested conduits consistent | blocker |
| `MutationResearchComposition` | Do the research lanes fit together | blocker |
| `SourceDrift` | Did your files change since | warning |
| `LinkIntegrity`, `ContractPeer`, `ClusterMembership` | Is the other end in the save | warning |
| `FramePosture` | Is the frame's note there | warning |
| `ConfigurationLoss` | Which hooks and loggers your program must supply | info |

- All follow `PersistenceAnalysisStrategy`. They hold nothing; the analyzer drops its list in `cleanup()`.
- **What looks odd:**
  11. **"clean" doesn't mean that the load will run now.** Check a checkpoint of the running world: "clean". Load it:
      refused, the frame `shop` exists (D73). The checks don't look at what is alive. *Run.*
  12. **The check doesn't look for the class in its module.** Rename `Coupon` after saving: the verdict is "warnings",
      for the changed file only. The load says "complete", leaves `Coupon` out and names it then. Only for a class of
      the started file is it a blocker (D77). *Run.*

### `ConduitHierarchy` and `RecordedPathRule`

- **`ConduitHierarchy`:** from the saved notes it rebuilds the chain of parents of each named lesser conduit, checks
  it, and orders parents first. A parent without a name has no note of its own; it stands inside its child's chain. A
  check and the loader use it. It holds nothing.
- **`RecordedPathRule`:** its job: a check opens a file that a record names only under the running program's source
  folders, never under folders that the record names (signed, #616). The drift check, `ImpactEngine` and the loader
  ask it. It holds only folder names, so it needs no cleanup.

### `SyntheticModule`, `_SyntheticModuleImportLoader`, `_SyntheticModuleMetaPathFinder`

- **What it does:** A real Python module built from text. Three steps: register (the finder knows it), publish (it
  stands in `sys.modules`), run its text. `materialize()` does all three, and makes empty parent packages. The finder
  is put first in Python's list of finders; the loader runs the text. A module that it displaces is put back later.
- **Why it's like that:** Melder leaves your own modules alone; agents add code as modules that Melder builds (D42).
  It can't be `Cleanable`, because Python's module type doesn't allow it, so it copies that behavior (its docstring).
- **Who relies on it:** the codegen room, the loader, the synthetic custody strategy, park and promote while
  recording. How an old class version is used again through it is in the loading sheet.
- **How it ends:** `cleanup()` unregisters it, gives the `sys.modules` place back, and drops its public names and its
  fields. The loader and finder hold nothing. The finder and the list of modules stay for the process; nothing in
  Melder calls `clear_import_registry()`.
- **What looks odd:**
  13. **No module ever has its dependencies written down.** So "a parked module stays published while another live one
      needs it" never applies: two modules, one imports the other, and the answer is "no dependents" (*run*). No code
      of Melder passes them in (*from reading*). It matters only with `remove_inactive_synthmodules` on (off by
      default). #347.
  14. **A cleaned module keeps the names that start with `_`,** and so what they hold. *Run.*

## The life of the record

| Call | What happens to the record |
| --- | --- |
| `activate` | Notes begin. Only the recorder's and the `Aether`'s settings are written, no existing world |
| `bind` | A class note and an index note |
| `bind_inactive` | The same, filed as parked |
| `notch_spell` | The class note moves between parked and active; the index note is written again |
| `cleanup_spell` | The class note is removed; the index note is written again, or removed |
| `conjure` | Book, frame and conduit notes |
| link, lend, cut, cluster | Contract, conduit and cluster notes written again or removed |
| end of a book or frame | Everything under it is removed |
| `deactivate` | Nothing more is written, and the questions raise. What is there stays |
| `create_profile`, `set_active_profile` | Later notes go to that profile |
| `create_checkpoint` | A copy of the whole profile, in memory. The oldest goes above the limit |
| `Crystallizer.cleanup` | The record and its checkpoints are cleaned. Files on disk stay |

## Questions for the owner

1. **Recording late, off and on again, or in a new profile (1 to 3).** Case: switch on after `bind(OrderBook)`, and the
   save loads "complete" without it. Should these be refused while a dynamic world has bound classes? I recommend yes:
   a clear error. It is simpler than taking a picture of a running world. The price: recording is switched on before
   the first bind, or not at all.
2. **Automatic checkpoints (4).** Case: a program builds its world, runs for a week, and stops: no save. I recommend:
   keep no clock thread, and say in the setting and the guide that it isn't a timer, and to save after start.
3. **The live copy (5).** Case: your database gets the frame, book and conduit, and no class. I recommend sending
   class notes, removals and switches too, as the setting promises.
4. **What the check leaves out (9, 12).** Case: `Coupon` is renamed, and the check only says that a file changed. I
   recommend two warnings: one for what the walk couldn't read, and one when the saved name isn't in the file's text.
   Both load no module (D80).
5. **Code outside the source folders (7).** Case: started from another folder, drift and impact go silent. I recommend
   one warning in the log when a bound class's file is outside your folders and isn't installed or Python's own.
