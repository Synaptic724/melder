<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: CrystalLoaderSystem: the restart and a load

- **From:** commit a64c4f24d (Melder 0.2.8355). Not built.
- **Built from:** the plan in part 2 of #512, all six points, signed off by the owner on 2026-12-29.
- **Design patch:** `architecture_design_patch.md`, in this folder.

Allowed by the design patch: "Each checkpoint holds the whole world, and a load needs no other file. Checkpoints of
older versions hold only what changed, and load as before, with those before them in their line."

## Purpose and boundary
Unchanged: the unfold of a checkpoint into a world, and the restart lane over the public calls.

## Before and after
- "local cache reload (fresh-ever pods legally boot empty) -> remote pull + re-flush into the local cache ->
  chain-verify gate (broken REFUSES) -> load_checkpoint on the checkpoint that the chain report names"
  after: it reads one checkpoint, the newest of the profile, from the folder or from the database. Only when that one
  is of an older format does it read them all, and check the chain, as before.
- "`load_checkpoint(id)`: the checkpoints of the target's profile and line of saves, up to the target, detach under the
  system lock"
  after: a whole checkpoint is loaded alone. One of an older format still takes those before it in its line.
- stays: stage order, fresh identities, all or nothing, the shortfalls, and the world that is built.

## Interface
- After a start only the loaded checkpoint is in memory. An older one is read with `reload_cached_checkpoint(id)` first.

## State and lifecycle
No change.

## Failure modes
- goes: a start refused because an older file of the run is missing (limit, hourly checkpoint never written, a failed
  upload, a deleted file).
- stays: an old chain that is broken refuses.

## Dependencies and order
After the record and the files. Validation: a restart opens one file; each row of the plan's table.

## Unknowns
3. How "the newest" is chosen (the file's name, or the time inside), and which wins when the folder and the database
   both have one.
