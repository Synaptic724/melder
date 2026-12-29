<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: AssetManagementSystem, with CrystallizerCache, ExternalPersistenceManager and the mesh contract

- **From:** commit a64c4f24d (Melder 0.2.8355). Not built.
- **Built from:** the plan in part 2 of #512, all six points, signed off by the owner on 2026-12-29.
- **Design patch:** `architecture_design_patch.md`, in this folder.

Allowed by the design patch: "Each checkpoint holds the whole world, and a load needs no other file. Checkpoints of
older versions hold only what changed, and load as before, with those before them in their line."

## Purpose and boundary
Bytes at rest: files and the database seam. Unchanged.

## Before and after
- "CrystallizerCache: profile-scoped layout `{data folder}/{profile}/{checkpoint_id}.json` (written whole under the
  writer's own temporary name, then renamed; (...))"
  after: `<id>.json.gz`, packed with gzip; plain files are still read. Written the same way.
- stays: "`enforce_cache_retention` FIFO-caps cached files at the checkpoint limit on every flush"; it counts both
  forms. Formations stay as they are.
- "`flush_checkpoint(id|None=all)`"
  after: without an id it writes and uploads only what isn't written and uploaded yet, and what failed before. When
  another database is attached, everything goes there once.
- "Both flush paths ship local-cache-first then upload" stays.

## Interface
- The cached item that the mesh contract describes changes with format 6.0.0; a handler gets the new keys.

## State and lifecycle
- new: it remembers what has been written and uploaded, in memory only.

## Failure modes
- stays: a refused save raises `StorageFolderError`, and who hears of it; lenient and strict uploads.
- new: an older Melder doesn't see `.json.gz` files in a folder, and refuses them from a database. No released version
  reads the data folder yet (0.2.8330 is the last release).

## Dependencies and order
After the record. Validation: a second `flush_checkpoint()` writes nothing; old and new files lie in one folder; a
newly attached database gets everything once.

## Unknowns
5. After a start only the loaded checkpoint is in memory. Does "everything goes there once" mean what is in memory, and
   not the files in the folder?
