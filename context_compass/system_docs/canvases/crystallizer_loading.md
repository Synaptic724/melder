<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Canvas: the Crystallizer, loading and storage

**Signed off:** Not yet. This is a draft.

The 19 modules and 19 classes of story #446, as they are today, at source 0.2.8431. The story lists 17 and 17:
`LoadCollisions` and `SaveManifest` are newer. A canvas says what an object does, why it was built like that, who
relies on it, and what looks odd. It changes nothing. Writing the notes and asking them questions is story #445, in
`crystallizer_recording.md`. The lines of this part's design that are signed stand in
`../design/src_components_design.md`, "Component: Crystallizer". The rest is a draft (#682).

- **Read by** a helper of melder_architect on 2027-01-02, at commit d9e5b1b03: the code of the loading and storage
  modules to their end, except the store's configuration, the SQLite adapter and the interface contract, which were
  read in outline. "Run" means a script that ran that day, on Windows.
- **A reason** is a decision of the owner with its number (`../design/decisions/INDEX.md`), a ticket, or what the
  code's own docstring says.
- **What looks odd** has a number that never changes, so that a ticket can name it.
- **The words:**
  - a *note*: a copy, in plain values, of one thing that exists (#445);
  - the *record*: all notes of one *profile*, a named set;
  - a *checkpoint*: a copy of a whole record at one moment. *To flush* it: to write it to disk;
  - a *formation*: a saved piece of a world, one conduit or one whole world of a frame;
  - an *index graft*: the saved versions of one index;
  - a *load*: building a saved world again; a *graft* puts an index graft into a running Spellbook;
  - a *module without a file* (the code says *synthetic module*): a Python module built from text in memory;
  - a *shortfall*: a line in the load report about something that wasn't built as saved.

## What this is for

This half of the Crystallizer keeps a world's record on disk, or in your own store, and builds the world again from
it. A load builds through the same calls that your program uses. It never builds over something that is there. When
it can't go on, it takes back what it built. What it can't build at all, such as a hook, it names in its report.

## How you use it

Run, on 0.2.8431. `pricing.py` holds a class `Pricing` whose `price()` returns 10. The first program saves.

```python
recorder = md.Crystallizer()
recorder.activate(md.CrystallizerConfiguration().with_defaults().activate())
recorder.create_profile("shop", activate=True)
settings = md.SpellbookConfiguration("shop").with_defaults().finalize()
book = md.Spellbook(aetheric_frame="shop", configuration=settings)
book.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None)
book.bind(spell=Pricing, existence="unique", permissions="create")
book.conjure(name="shop-root")
checkpoint_id = recorder.create_checkpoint(description="shop at start")
print("on disk:", recorder.list_cached_checkpoint_ids())      # on disk: []
recorder.flush_checkpoint(checkpoint_id)
print("on disk:", len(recorder.list_cached_checkpoint_ids()), "file")   # on disk: 1 file
conduit_id = next(iter(recorder.checkpoint_replay_data(checkpoint_id)["payloads"]["conduit"]))
recorder.save_formation("till", conduit_id=conduit_id)
```

A second program, started later, loads it.

```python
report = md.CrystallizerBootstrap().with_profile("shop").bootstrap()
restore = report["restore_report"]
print("load:", restore["status"], restore["built_counts"])
print("shortfalls:", [row["reason"] for row in restore["shortfalls"]])
root = md.Aether().get_conduit_by_name("shop-root", "shop")
print("price:", root.meld(Pricing).price())
md.Crystallizer().restore_formation("till")                    # the root is there already
```

It prints:

```
load: complete {'frame': 1, 'spellbook': 1, 'spell_active': 1, 'conduit': 1}
shortfalls: ['crystallizer_policy_recorded_reload_is_boot_time_act']
price: 10
Load refused, because something that it brings is there already. Nothing was built, and what is alive is unchanged:
  - The conduit 'shop-root' already exists in the frame 'shop'. End it with permanent_cleanup(), or ...
```

## The story of one trip

1. `create_checkpoint` copies the whole record of the profile into a `PersistenceCrystal`, which gets a manifest
   (Python and Melder versions, record format, day). It stays in memory, in the `PersistenceSystem`.
2. `flush_checkpoint` hands it to the `AssetManagementSystem`. The `CrystallizerCache` writes one gzip file under
   the profile's folder, whole or not at all. With a store attached, the `ExternalPersistenceManager` sends it there
   too.
3. A new process runs `CrystallizerBootstrap`. It switches recording on, makes the profile the active one, takes the
   newest checkpoint from the folder or the store, and asks the `Crystallizer` to load it.
4. The `CrystalLoaderSystem` takes a claim on all worlds (Aetheric Mediator) and holds back other changes
   (LoadGate). `LoadAdmission` makes a `LoadPlan`.
5. `RestoreEngine` reads the plan: refuses a save of another Python series; runs the checks of #445 and refuses on
   a blocker; asks `LoadCollisions` what is in the way and refuses with each thing named.
6. It builds, in this order: Aether settings, research, Nexus, frames, then each Spellbook (bind the active
   versions, conjure, bind the parked ones, notch, lesser scopes), then links, clusters, loans, and last the link
   policies and blocks. A worker pool of four builds side by side what doesn't depend on each other.
7. Each class is imported from its module and bound with the public call. The report maps old ids to new ones.
8. When a step fails, everything built is ended, newest first, and the error names the step. Otherwise the report
   says "complete" and lists shortfalls. The claim and the LoadGate are let go.

## Using an old version of a class again

The owner's route (2026-12-31, #628): take the old version's source from the record, put it into a module without a
file, and bind the class from that module while the program runs. No file is needed. A load doesn't set out to
rerun your own module code.

**What it needs.** The text has to be in the record. For a class from a file it is there only when source retention
was on when that version was bound (`with_retain_user_sources(True)`, off by default). For a module without a file
it is always there. A load builds one version of a file's class, the one that the file holds now; the older one is
left out and named (`version_left_out_file_holds_one`). Its text stays in the checkpoint that was loaded.

**The route, run in three processes.** Version 1 answered 10, version 2 answers 20. The program swapped with
`bind_inactive` and `notch_spell`, with retention on, and saved. The second process loads:

```python
report = md.CrystallizerBootstrap().with_crystallizer_configuration(
    md.CrystallizerConfiguration().with_defaults().with_retain_user_sources(True)
).with_profile("shop").bootstrap()                      # status "complete", version 1 left out
root = md.Aether().get_conduit_by_name("shop-root", "shop")

# 1. The old text, from the checkpoint that was loaded. old_id: what bind() returned for version 1.
saved = md.Crystallizer().checkpoint_replay_data(report["restored_checkpoint_id"])["payloads"]["spell_crystal"]
source = saved[old_id]["user_module_sources"]["pricing"]["source_text"]

# 2. Into a module without a file, with the call of a codegen room.
nexus = md.Nexus()
settings = nexus.create_configuration()
settings.with_rift_creation_enabled(True)
settings.with_allowed_target_frame_names(["shop"])
nexus.activate(settings)
rift_settings = nexus.create_rift_configuration()
rift_settings.with_space_type("codegen")
rift = nexus.create_rift(configuration=rift_settings, rift_name="restorer")
rift.mark_active()
nexus.get_frame_acl_builder("shop").begin_codegen_change(reason="old version").use_profile(
    "permissive").enable_imports().allow_import_module_roots("math").commit_change()
rift.create_frame_link("shop")
rift.space.command_system.materialize_codegen(source, module_name="pricing_v1", frame_name="shop")

# 3. Bind from it into the same index, and notch to it. new_id: version 2.
index = root.get_spell_by_spell_id(new_id, "shop").spell_index
back_id = root.bind_inactive(spell=sys.modules["pricing_v1"].Pricing, spell_index=index, existence="many",
                             permissions="create", binding_name="pricing")
root.notch_spell(spell_index=index, spell_id=back_id)
print(root.meld("Pricing", binding_name="pricing").price())    # 10
```

- The world has to be open to rooms (`rift_enabled`), which is set when the world is configured.
- The room switched Nexus on, so later checkpoints hold Nexus, and a load brings it.
- With the default rules of a room, the call refuses the text: "Import statements are not allowed".
- `back_id` is not `old_id`: a module's name is part of an id.
- The next checkpoint holds this version with its text. A third process loaded it with no shortfall for a version,
  and the world answered 10.
- `old_id` and `new_id` have to be kept by the program, or found in the report and the checkpoint.
- A program without a room can build the module with `SyntheticModule` itself. That class is marked internal.
- A start with `CrystallizerBootstrap` records with the default settings unless you give yours, so retention is off
  again.

## In one look

| Object | In one sentence | What looks odd |
| --- | --- | --- |
| `PersistenceSystem` | Holds the profiles and the checkpoints in memory | nothing |
| `PersistenceProfile` | The notes of one profile | nothing |
| `PersistenceCrystal` | One checkpoint | nothing |
| `RecordVersion`, `SaveManifest` | What format and what Python a save has | nothing |
| `AssetManagementSystem` | Moves saves between memory, folder and store | nothing |
| `CrystallizerCache` | The files on disk | nothing |
| `ExternalPersistenceManager`, its configuration | Your own store, through your functions | 1 |
| `MeshInterfaceContract`, `SqliteMeshAdapter` | What those functions must do; a ready store on SQLite | nothing |
| `CrystalLoaderSystem` | Runs one load at a time | 2 |
| `LoadAdmission`, `LoadPlan` | What a load is going to do | nothing |
| `LoadCollisions` | What is in the way of a load | nothing |
| `RestoreEngine`, `RestoreReport` | Builds, takes back, reports | 3, 4, 5, 6, 7 |
| `user_world_rebuild` (functions) | Builds your modules from kept text when the file is gone | nothing |
| `GraftRunner` | Puts one saved index into a running Spellbook | 8 |
| `CrystallizerBootstrap` | Start again after a restart | 9 |

**New finds:** 2, 3, 4, 8, 9. **With a ticket:** 1 (#301), 5 (#630), 6 (#520), 7 (#556).

## The objects

### `PersistenceSystem`, `PersistenceProfile`, `PersistenceCrystal`

- **What they do:** The system holds the profiles, which one is active, and the checkpoints (at most 100, oldest
  first out). The profile holds one note per thing and copies only what changed since the last checkpoint, so two
  checkpoints can share a payload in memory. A `PersistenceCrystal` is one checkpoint: the whole record, its
  number, its profile, its manifest.
- **Why it's like that:** Each checkpoint holds the whole world, so a load needs no other file (D70). Saves of
  older versions hold only changes and are read as a line of parts (#512).
- **Who relies on them:** the Crystallizer, the file side, the loader.
- **How they end:** The system cleans its profiles, which clean their notes, then its checkpoints. A checkpoint
  deletes only its references, so another one that shares a payload keeps it (signed).

### `RecordVersion` and `SaveManifest`

- **What they do:** The format number of every save (6.6.0). A reader takes major 5 and 6 and refuses older and
  newer. The manifest says which Python and Melder made a save; another Python series is refused before anything is
  built.
- **Why:** Nothing saved is converted (D69). On another Python series every id changes (#625, signed).
- **How they end:** They hold nothing.

### `AssetManagementSystem` and `CrystallizerCache`

- **What they do:** The system writes checkpoints and formations, reads them back, and sends them to your store.
  The cache holds the files: one folder per profile, a gzip file per checkpoint, a `__formations__` folder with one
  JSON file per formation. Above the limit the checkpoint saved longest ago goes. A formation of a name that is
  there replaces it.
- **Why:** What people saved lies in the user's data folder, never in the package (D66). A file is written under a
  temporary name and renamed, so a half file is never read; Windows retries the rename for 3 seconds (#540).
- **Who relies on them:** the Crystallizer, the bootstrap.
- **How they end:** The Crystallizer cleans the system, which cleans the manager and the cache. Files stay.
- **To know (read):** a checkpoint is written only when you flush; a formation is written at once.

### `ExternalPersistenceManager` and its configuration

- **What it does:** Calls your functions to save, fetch, list and delete. Two sets: one for checkpoints, one for
  any kind (checkpoint, formation, graft, live notes). Writes are sent after the folder write.
- **Why:** Melder needs no database package; the program brings its functions and secrets (docstring).
- **Who relies on it:** the file side, the bootstrap, graft storage.
- **How it ends:** The asset system owns it; a new one replaces and cleans the old one. It cleans its
  configuration.
- **What looks odd:**
  1. **A failed upload is only counted.** By default an error of your function is caught, the count goes up, and
     the flush succeeds. Whoever doesn't ask `describe_external_persistence_manager()` hears nothing. With the
     folder's limit, the only copy could go (#301, open; `with_strict_uploads` raises instead). *Read.*

### `MeshInterfaceContract` and `SqliteMeshAdapter`

- **What they do:** The first says, as data, what each function gets and returns. The second is a ready-made set of
  four functions over one SQLite table; `register_with` puts them into a configuration.
- **How they end:** The contract holds nothing. The adapter holds its path and opens a connection per call (read in
  outline).

### `CrystalLoaderSystem`

- **What it does:** Runs `load_checkpoint` and `restore_formation`, one at a time: claim, LoadGate, plan, build,
  release. It owns the worker pool and the identity under which it claims.
- **Why:** A load keeps its claim as long as it runs (D37), so no other thread makes a world during it.
- **Who relies on it:** the Crystallizer. **How it ends:** it cleans its admission, its pool and its identity.
- **What looks odd:**
  2. **`describe_last_load` has no caller.** The loader keeps the last report, and no public call reaches it. *Read.*

### `LoadAdmission` and `LoadPlan`

- **What they do:** Admission takes the checkpoint (or its parts) or the formation, moves a formation to another
  frame when asked, makes a `LoadPlan`, runs the engine, and judges the result for the scope. The plan is plain
  data for one load and cleaned after it.
- **How they end:** The loader cleans them.

### `LoadCollisions`

- **What it does:** Before the first build step, compares what the load brings with what is alive: frames, conduit
  and cluster names, classes bound already, taken addresses, modules without a file that hold other code, an active
  Nexus or MutationResearch. Each row says how to clear it. With `skip_existing`, a taken conduit or cluster name
  is allowed.
- **Why:** A load never builds over something that is there (D73, #499).
- **How it ends:** Static; holds nothing.

### `RestoreEngine` and `RestoreReport`

- **What they do:** The engine folds the saved notes into one world, builds it through the public calls, keeps the
  way back for each built thing, and ends them all when a step fails. The report counts what was built and lists
  shortfalls, id changes and bindings that came out differently.
- **Why:** There are no special loaders (D29); all or nothing (D73).
- **Who relies on them:** `LoadAdmission`, and through it every load.
- **How they end:** Single use. The engine cleans its report only when it was never run; the caller cleans it
  after reading it. Built objects stay with the program.
- **What looks odd:**
  3. **Modules without a file are built in the order of their names, not of their imports.** Module `alpha_root`
     imports module `zeta_dep`. The load says "complete", names `synthetic_module_rebuild_failed (alpha_root): No
     module named 'zeta_dep'`, the class is missing, and the half-run `alpha_root` stays loaded. The checkpoint
     saves the right order; the load doesn't use it. *Run.*
  4. **A load runs modules without a file at once, also one that is imported only inside a method.** Your own kept
     modules run only when imported (#539, signed). *Run.*
  5. **A version left out isn't in later saves.** The save that was loaded still holds it (#630, open). *Run by
     melder_0 (#628).*
  6. **A failed load keeps the settings that it gave an Aether that had none** (#520, backlog). *Ticket.*
  7. **A saved research history keeps old ids when ids change** (#556, parked). *Ticket.*

### `user_world_rebuild`

- **What it does:** When a class can't be imported because its file is gone, it registers the kept text of that
  module and of what it needs. Python runs each one when something imports it. A file that is there always wins.
  Kept text that doesn't match its hash isn't used.
- **Why:** #539 (signed), #616 (which network shares are asked).
- **Who relies on it:** the engine and the graft. **How it ends:** functions; they hold nothing.

### `GraftRunner`

- **What it does:** Binds a graft record into a conjured Spellbook: the selected version first, then the others,
  parked; or all of them into an index that is there (`merge_into_index`). A version that is bound already refuses
  the graft, unless `skip_resident`.
- **Why:** One grain below a conduit: move one index's versions, with its lending rule.
- **Who relies on it:** `graft_index`. **How it ends:** single use, cleaned by the call.
- **What looks odd:**
  8. **A graft doesn't build modules without a file, although the record holds their text.** A graft of a class
     from such a module into a new program raises "could not hydrate (see shortfalls for the cause)", and the
     shortfalls are lost with the error. A checkpoint load builds it. *Run.*

### `CrystallizerBootstrap`

- **What it does:** Settings, profile, store, newest checkpoint, formations, check of the line, load. One use.
- **Why:** So that a restarted program needs one call.
- **Who relies on it:** programs at their start. **How it ends:** it cleans the settings that were never used.
- **What looks odd:**
  9. **`with_preflight_gate` changes nothing.** It's kept for old callers; the check always runs. *Read.*

## The life of a checkpoint

| Call | What happens |
| --- | --- |
| `create_checkpoint` | In memory, with a manifest. The oldest goes above the limit |
| automatic checkpoint | The same, on a change after the interval; written only with `auto_flush_checkpoints` |
| `flush_checkpoint` | Written to the profile's folder; sent to the store |
| `reload_cached_checkpoint` | Read back into memory |
| `CrystallizerBootstrap` | Reads only the newest, and loads it |
| `load_checkpoint` | Builds the world; the checkpoint stays as it was |
| `delete_cached_checkpoint` | The file goes |
| `Crystallizer.cleanup` | Memory is cleaned. Files stay |

## Questions for the owner

1. **The old-version route without a room.** Case: a program with no rooms wants version 1 of `Pricing` back. Today
   it needs Nexus, a world open to rooms and rules that allow the imports, or `SyntheticModule`, which is marked
   internal. I recommend: say that a program may use `SyntheticModule` for this, and write the route into the guide.
2. **Retention is off by default.** Case: swap `Pricing` to version 2 and save with the defaults: version 1's text
   is nowhere. I recommend: leave the default, and say in the guide that it has to be on before version 1 is bound.
3. **Modules without a file: build them in import order, and run each only when imported?** Cases: `alpha_root`
   and `zeta_dep` (3), and the late import (4). I recommend yes: treat them like your own kept modules (#539).
4. **Should a graft build them too?** Case: a room's class grafted into a second program (8). I recommend yes, as a
   load does.
5. **Should the three kinds of save behave alike on disk?** Case: a formation is a file at once, a checkpoint only
   after a flush, and a graft only reaches your store. I recommend: keep it, and say it in one place in the guide.
