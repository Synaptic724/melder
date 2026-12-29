<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the whole

- **From:** commit a64c4f24d (Melder 0.2.8355). Not built.
- **Built from:** the plan in part 2 of #512, all six points, signed off by the owner on 2026-12-29.
- **Design patch:** `architecture_design_patch.md`, in this folder.

Allowed by the design patch: "Each checkpoint holds the whole world, and a load needs no other file. Checkpoints of
older versions hold only what changed, and load as before, with those before them in their line."

## Scope and non-goals
- Scope: what a checkpoint holds, the record format, its files, what a start reads, what a flush writes.
- Not: formations (stay as they are), what a load builds and in which order, the checkpoint limit, the meld path.

## Changed components
| Part | File |
| --- | --- |
| PersistenceSystem, PersistenceProfile, PersistenceCrystal, RecordVersion | `component_patch_persistence_system.md` |
| AssetManagementSystem, CrystallizerCache, ExternalPersistenceManager, the mesh contract | `component_patch_asset_management.md` |
| CrystalLoaderSystem: the restart and a load | `component_patch_crystal_loader_system.md`, `code_description_patch_crystal_loader_system.md` |
| Crystallizer: its public calls | `component_patch_crystallizer.md` |

## Boundary deltas (`src_architecture.md`)
- "Durability layering": "... and a restore of the profile's newest checkpoint, the one made last"
  after: a start reads one file, the newest of the profile, from the folder or the database. Only when that one is of
  an older format does it read them all.
- "Lines of saves": "A load takes the checkpoints of one line up to the one asked for" and "Known fault: above the
  checkpoint limit a save deletes the first checkpoint of its run, and the restart is then refused (GitHub #512)."
  after: each checkpoint holds the whole world, and a load needs no other file. Lines are read for checkpoints of
  0.2.8354 and 0.2.8355, and no longer written. The known fault goes.
- "Persistence Subsystem Topology": "THE RECORD - profiles, journal" -> the journal goes.
- "RecordVersion ("5.2.0")", both places -> "6.0.0".
- C1 and the recorded-state entry: "journal and checkpoint capture", "the passive profile journals and captures its
  name" -> it records and captures.

## Invariants
- MUST: every checkpoint written from now on loads with no other file.
- MUST: checkpoints of the formats 5.0 to 5.2 still load, and two runs' old files in one folder don't mix.
- MUST: a bind, a conjure and a meld don't get slower; the limit and "the oldest goes first" stay.

## Migration and the open transition
- Two forms of file in one folder: increments (`<id>.json`, 5.x; no writer after this change; read by a load and a
  start) and whole ones (`<id>.json.gz`, 6.0.0). No step ends the old form: they load as before.
- Nothing is converted. The limit counts both.

## Rollback
One commit. Files saved in the new format can't be read after going back.

## Validation and evidence
Each row of the plan's first table as a test that fails today, with the folder and with a database; the four checks
of the design patch. Not run.

## Tickets
#512; #301 is answered by it. #499 changes the same load and comes after.

## Unknowns
The five questions in the component patches, sent to melder_0.
