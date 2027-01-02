# Crystallizer: draft for the whole design (#663)

**Signed off:** Not yet. Lines marked with a decision or a ticket are signed already.

## For src_architecture_design.md

### Main parts

- **Crystallizer Root, Persistence Record, And Module-World Surfaces** owns the record of a dynamic world's
  structure, its checkpoints and saved pieces, and the modules that it builds from saved text. It is there to save
  a world's shape, build it again in another run, and answer questions about what was recorded (*recovered*, read).

### Who may use what

- **It may use** Aether, AethericFrame, the Aetheric Mediator, Spellbook, Binding Pipeline, SpellCompiler,
  Conduit, ConduitWard, MutationResearch, Nexus and Storage Folders. An external store is reached only through the
  functions that the program gives it (*recovered*, read).
- **May use it:** every part that changes structure, to report what it did. MutationResearch and the Nexus rooms,
  to read. Programs and agents, through its public calls (*recovered*, read).
- **Forbidden:** nobody else writes the record. While it records, it doesn't bind, notch or end anything in a
  world (*recovered*, read). A world is built again only through the normal public calls (D29).

### What holds everywhere

- While the Crystallizer is off, nothing is different: it only listens (D38). Only a dynamic world is recorded
  (D28).
- A saved record is code, and has to be kept as safe as code (signed, #625, #616).
- A saved world belongs to the Python series that saved it (signed, #625).
- "A load never builds over something that is there" already stands under "Loading what was saved" (D73).

### Open questions: Crystallizer

The two questions that stand there today stay (a failed automatic checkpoint; a program of one file). New:

1. **Should recording that starts late be refused?** Case: bind `OrderBook`, switch recording on, save, load in a
   new run: the load says "complete", and there is no `OrderBook`. D38's reason is that a recorded world must not
   start out wrong. *Proposed:* a clear error when recording is switched on while a dynamic Book has bound classes.
2. **How does a program without a room bring an old version back?** Case: a load leaves version 1 of `Pricing`
   out. Its text is in the saved checkpoint. A codegen room can make a module from it, but needs Nexus, a world
   open to rooms, and rules that allow the text's imports, which the default rules refuse. The module class
   itself is marked internal. *Proposed:* a program may use `SyntheticModule` for this, and the guide says that
   source retention has to be on before version 1 is bound.
3. **Should a module without a file run at load only when the program imports it?** Case: an agent's module
   imports `report_mail` inside a method. A load runs `report_mail` at once. Your own kept modules don't do that
   (#539). *Proposed:* the same rule for both.
4. **Should a graft build the modules that an agent wrote?** Case: a graft of a class from such a module into a
   program that doesn't have it is refused, although the record holds the text. A checkpoint load builds it.
   *Proposed:* yes, as a load does.

## For src_components_design.md

### Component: Crystallizer Root, Persistence Record, And Module-World Surfaces

- **Signed off:** 2026-12-31, #616 and #625 (with #539): the lines marked with them. The rest is a draft (#682).
- **Job:** records the structure of dynamic worlds as plain data, answers questions about it, saves it and builds
  it again. It keeps no live object and runs no meld; parts tell it what they did (*recovered*, read).
- **Promises:**
  - Everything that Melder saves for a later load carries a manifest: the Python and Melder versions that made it,
    the record's format and the day. (signed, #625)
  - A load or a graft of a save made under another Python series, such as 3.15 for a save from 3.14, is refused
    before anything is built, and the error names both. Any release of the same series loads. A save without a
    manifest loads as before, and the report says that it names no Python. (signed, #625)
  - Saved source runs only when it matches the hash recorded with it; what doesn't match is left out and reported.
    A saved record is code, and has to be kept as safe as code. (signed, #625, #616)
  - A record holds no Nexus token, only that one was set. After a load the program supplies it again, and until
    then the requirement refuses every call. (signed, #625)
  - A load that builds modules from kept source runs each one only when the program imports it. (signed, #539)
  - Checking a saved record opens a file that the record names only under the program's `user_source_root_paths`,
    or the working directory when none is set. The roots are the running program's, never the record's. Any other
    path, a network share included, is reported and not opened, and counts as not checked. (signed, #616)
  - A restore or a graft doesn't contact a network share outside those roots, and doesn't run the record's saved
    copy of a module recorded there. The report says so, and names the setting that allows it. (signed, #616)
  - Neither a bind nor the check before a load loads a module that the program hasn't loaded (D80). A saved class
    names each installed package that its modules import, with its version (D81).
  - Each checkpoint holds the whole world (D70), and nothing saved is converted (D69). A load never builds over
    something that is there, and one that fails takes back all that it built (D73).
  - A program of one file gets back what it saved; when a class of that file is gone, nothing loads (D76, D77).
  - Of several saved versions of one class from a file, a load builds one, from what the file holds now; the
    others are left out and named, and the rest loads (signed, #621).
  - An old version is used again by putting its saved source into a module without a file and binding from that
    module, while the program runs. No file is needed, and a load doesn't set out to rerun the user's module code
    (signed, #628).
- **What people see:**
  - `CrystallizerBootstrap` starts a program again from the newest checkpoint of its profile. A failed upload to
    the program's own store is only counted, unless strict uploads are set (*recovered*, read; #301).
  - A new checkpoint is in memory until it is flushed; a formation (a saved piece: one conduit or one world) is
    written at once; an index graft is handed over as data. The automatic checkpoint (every 60 minutes by default)
    is made only when something changes, and isn't written to disk by default (*recovered*, run).
  - "complete" doesn't mean all: what couldn't be built, such as hooks, objects or a version left out, is listed
    in the load report as shortfalls. A version left out isn't in later saves (*recovered*, run; #630).
  - Recording switched on after a bind, or off and on again, misses what happened meanwhile, without a word
    (*recovered*, run).
  - The route to an old version today, which needs its source retention (off by default): read its text from the
    saved checkpoint (`checkpoint_replay_data`), make a module from it in a codegen room (`materialize_codegen`),
    bind it with `bind_inactive` into the same index with the same binding name, and `notch_spell` to it. Its id is
    new, because the module's name is part of an id. The next save keeps it with its text (*recovered*, run).
- **Always holds:**
  - One note for each recorded thing, of plain data only; a newer one replaces it, a removal takes it out. A
    checkpoint never changes after it is made (*recovered*, read).
  - **Cleanup** (D57, D64): the Aether owns the Crystallizer and ends it after the worlds: its loader, its saving
    side, the record with its checkpoints, its settings, and last its logger. Saved files stay. A replaced note is
    ended at once, so nobody keeps one. A failed load ends what it built, newest first. A module that a load or a
    room built stays until somebody ends it with its `cleanup()` (*recovered*, read).
  - **Threads** (D62, D63): one for the process, callable from every thread; each write of the record is under its
    profile's lock. Loads run one at a time, on four worker threads by default, and hold back other changes of
    structure and new worlds until they end (D37). An automatic checkpoint runs on the thread whose change set it
    off; there is no thread of its own (*recovered*, read).
- **Used by, and uses:** as under "Who may use what" in the architecture design (*recovered*, read).
- **How we'll know:** one check for each promise: manifest; series refusal; changed text not run; no token; late
  import not run; check and share stay inside the roots; off means no difference; automatic world records nothing;
  bind loads no module; packages named; each checkpoint loads alone; load over a live name refused; failed load
  leaves nothing; left-out version named; the old-version route answers with the old code, also after a restart.
- **Known differences:**
  - #539: a load runs each saved module that has no file, such as an agent's, also one that the program imports
    only inside a method (run; no ticket).
  - D30: such a module that imports another one whose name sorts after its own isn't built: its class is missing,
    the load says "complete", and the half-run module stays loaded (run; no ticket).
  - D30 also: a version parked alone (#219), old ids in research histories (#556), a cached function (#567).
  - D73: a failed load leaves the settings that it gave an Aether that had none (#520).
  - Further finds are kept off the public repository until they are repaired.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`,
  `principles/information_hiding`, `deployment/modular_monolith`, `concurrency/structured_concurrency` and the
  free-threading page of `concurrency` (D59, D61, D63). Here: notes of plain data, replaced on change; a load
  keeps the way back of each thing that it builds, and writes a few private fields of other parts (`hld.md`,
  section 3).
- **Details:** the canvases `crystallizer_recording.md` and `crystallizer_loading.md`, not signed off.
- **Why:** #616, #625, #539, #621, #628; `decisions/INDEX.md`, D28, D29, D37, D38, D69, D70, D73, D76, D77, D80,
  D81. Built in Melder 0.2.8410, 0.2.8413 (how a share root is spelled), 0.2.8420 and 0.2.8422.

## Evidence

Paths are below `src/melder/crystallizer/` unless said otherwise. Runs: 0.2.8431, 2027-01-02, on Windows.

- **Main parts, who may use what:** list of uses from the 466 architecture patch (read by melder_design_eng at
  95febb9be); `asset_management/` uses `StorageFolders`; the record is written only by `persistence/`.
- **Signed lines:** the entry "Component: Crystallizer" in `src_components_design.md`, word for word. Tickets per
  line: manifest, series, token from #625's plan and `persistence/record_version.py` (6.6); lazy run #539's plan;
  paths and shares #616, `crystal_analysis/recorded_path_rule.py`. The hash line is in the same approval.
- **#628 line:** ticket #628, "Outcome" (the owner's decision of 2026-12-31).
- **Before activate raises:** `crystallizer.py` `_require_activated`, 3273-3286.
- **Saves, automatic checkpoint:** `configuration/crystallizer_configuration.py` 824-835 (`auto_flush_checkpoints`
  False, 60 minutes, retention off); `crystallizer.py` 796-855 (ticker runs on a report), 2448-2504;
  `persistence/persistence_profile.py` 905-975 (graft is a dict). Run by the helper: a 1 minute interval makes no
  checkpoint until the next change.
- **Refused load, failed load:** `crystal_loader_system/load_collisions.py`; `restore_engine.py` 1013-1024.
- **Shortfalls, left-out version:** `restore_engine.py` 3051-3075, 3802-3866; run: "save, load, again" route
  script: load "complete" with `version_left_out_file_holds_one: pricing.Pricing`. #630's body for later saves.
- **Source retention:** `user_module_sources` empty unless `retain_user_sources`; `spell_crystal.py` describe.
- **Old-version route:** run in three processes. Save: version 1 (answers 10), hot-swap to version 2 (20), flush.
  Load: version 1 left out, answers 20. `checkpoint_replay_data(...)["payloads"]["spell_crystal"][old]` holds the
  text. Codegen room with `permissive` profile, `enable_imports`, `allow_import_module_roots("math")`;
  `materialize_codegen` -> `bind_inactive` -> `notch_spell`: answers 10. Third process loads: 10, no file for it.
  With the default `safe` profile the same text was refused: "Import statements are not allowed".
  `synthetic_module.py` 317 marks `SyntheticModule` `AGENT_ACCESS: internal`.
- **Late recording:** run by the helper; see `crystallizer_recording.md`, "What looks odd" 1 to 3.
- **Notes replaced, checkpoint fixed:** `persistence_profile.py` `_replace_mapped`, `capture_whole`;
  `persistence_crystal.py` (payloads copied).
- **Cleanup and threads:** `persistence_system.py`, `asset_management_system.py`, `crystal_loader_system.py`
  cleanup methods; `restore_engine.py` `_teardown_built`; `synthetic_module.py` cleanup (nothing in Melder calls
  `clear_import_registry`). `crystal_loader_system.py` 387-561 (lock, plane claim, LoadGate). Four workers:
  `restore_scheduler_workers` 4.
- **Fileless modules run at load, order:** `restore_engine.py` `_rebuild_synthetic_world` (3940-4030): sorted by
  dot depth and name, not by the saved load order; it publishes and runs each. Run (two processes): module
  `alpha_root` importing `zeta_dep` -> `synthetic_module_rebuild_failed (alpha_root): No module named
  'zeta_dep'`, status "complete", `alpha_root` left in `sys.modules`. Module `lazy_root` importing `lazy_dep`
  inside a method: `lazy_dep` ran during the load.
- **Graft of a fileless module:** run: `capture_index_graft` holds `synthetic_module_sources`; `graft_index` in a
  new process raises ValueError "could not hydrate". `graft_runner.py` `_hydrate` rebuilds only user sources.
- **#219, #556, #567, #520:** the tickets' bodies; none re-run.
