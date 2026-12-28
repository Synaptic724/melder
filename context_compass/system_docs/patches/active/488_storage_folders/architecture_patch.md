<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the whole

- **From:** commit 52edd4360 (Melder 0.2.8353). Not built. Design patch: `architecture_design_patch.md`, in this folder.
- **Built from:** the plan in part 2 of #488. The owner has said yes to the plan (melder_0, 2026-12-28).

Why: saved files lie inside the installed package, a restart can load an older world or refuse, and build plans have no
limit (#488, #506, #509, #510, #511). Decided: the owner, D66, D67, D69; the rest is the plan.
Also considered: a folder of build plans for each world (a conjure with a full folder would cost 3.8 ms instead of 0.8).

## Before and after (`src_architecture.md`)

- "Durability layering"
  before: "local cache (profile folders under __crystallizer_cache__, FIFO file cap ...)"
  after:  the local files lie in the data folder that `StorageFolders` names, a folder for each profile; the cap stays.
- "a restore of the profile's checkpoint that came into memory last (not always the newest one, GitHub #511)"
  after:  a restore of the profile's newest checkpoint, the one made last.
- "RecordVersion is "5.1.0"" and "RECORD VERSIONING: RecordVersion ("5.1.0") stamps every durable artifact"
  after:  "5.2.0": a checkpoint carries its line's id and its number in the line. A checkpoint without them loads as
          before. Readers of 5.x still read it.
- The bind guard's cache: "a `.meldercache` under `__melder_cache__/__bind_guard__/`"
  after:  under the cache folder of this version and this installed copy. Still an accelerator, never the source.
- **New:** a part at the bottom, `StorageFolders`, says where everything lies. It uses nothing else of Melder. The
  Aether owns one; Crystallizer, Spellbook and the loader at import ask it. No part works out a folder itself.
- **Goes:** `src/melder/__melder_cache__/`. Melder writes nothing inside its installed package.
- **Stays:** the meld path, atomic writes (another name, then a rename), the checkpoint limit and which file goes first.

## Tests and checks (`tests_architecture.md`, `tests_components.md`)

- after: the whole suite gets a `MELDER_HOME` of its own, so no test writes into the user's folders.
- after: tests that name the place of a build plan change (about 17 files); tests that send checkpoints to a folder of
  their own keep doing it (21 files).
- "default conjure-cache root (`src/melder/__melder_cache__/__conjure_cache__/<frame>/` from a source checkout)"
  after:  the cache folder under the suite's `MELDER_HOME`.
- "`aetheric_frame_configuration.py` (`resolve_conjure_cache_root_path`)": goes with the method.
- new: the eight checks of the design, four starts in a row, a restart with a database, `import melder` with open
  files as errors, two first starts of a new version at once, a newer version's folder and a foreign one stay.

Components: `component_patch_storage_folders.md`, `_import_loader.md`, `_aether.md`, `_aetheric_frame.md`,
`_spellbook.md`, `_crystallizer.md`.
