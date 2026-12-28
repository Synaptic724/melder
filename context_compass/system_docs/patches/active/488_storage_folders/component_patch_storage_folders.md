<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: StorageFolders (new part)

- **From:** commit 52edd4360 (Melder 0.2.8353). Not built. Design patch: `architecture_design_patch.md`, in this folder.
- **Built from:** the plan in part 2 of #488. The owner has said yes to the plan (melder_0, 2026-12-28).

Purpose and boundary: says where every stored file lies. Lives in `utilities/storage/storage_folders.py`; MUST NOT use
any other part of Melder, so code that runs at import can use it.

## Behavior
- before: each part works out a folder under the installed package.
- after:  a cache folder and a data folder for the operating system (table in the design patch). `MELDER_HOME`, an
          absolute path, moves both.
- after:  the cache folder holds one folder for each version, named `melder-<version>`, and in it one for each installed
          copy, named by a short hash of the folder the package is installed in.
- after:  the data folder is one for all versions, with a folder for each profile.

## Interface
- A program can set the folder on the Aether's configuration before its first world
  (`AetherConfiguration.with_melder_home(path)`, the same path as `MELDER_HOME`). What the import writes follows
  `MELDER_HOME` only. `Aether().storage_folders` shows both folders.

## State, lifecycle and cleanup
- Owned by the Aether, which ends it. On disk it deletes the folders of older versions when it finds none of its own:
  only a folder with such a name and a lower version, never a newer one; two processes may do this at once; what can't
  be deleted is left for the next time.

## Failure modes
- A relative `MELDER_HOME`: the import goes on without its cache; the first world raises and names the variable.
- No home folder: treated like a folder that can't be written.

## Dependencies and order
- Built first: the loader and the Aether use it.

## Validation
- With `MELDER_HOME` set, nothing is written outside it. With the package read-only: bind, conjure, save, start again,
  load.

## Open
None. The loader at import makes a `StorageFolders` of its own, which reads `MELDER_HOME` and holds only paths; the
Aether makes its own when it's built (melder_0, 2026-12-28).
