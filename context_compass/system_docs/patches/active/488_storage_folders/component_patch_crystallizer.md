<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Crystallizer Root, Persistence Record (checkpoints and formations)

- **From:** commit 52edd4360 (Melder 0.2.8353). Not built. Design patch: `architecture_design_patch.md`, in this folder.
- **Built from:** the plan in part 2 of #488. The owner has said yes to the plan (melder_0, 2026-12-28).

## Behavior (`src_components.md`, "Crystallizer Persistence & Restore" and "CrystallizerBootstrap")
- "`__crystallizer_cache__/{profile}/{checkpoint_id}.json` (atomic tmp+replace; legacy flat paths tolerated on read)"
  after:  in the data folder, a folder for each profile; written whole under another name, then renamed.
  after:  two programs that save a formation under one name at once each write their own temporary file.
- "load_checkpoint on the profile's checkpoint that came into memory last (...GitHub #511)"
  after:  the profile's newest checkpoint, the one made last.
- "`create_checkpoint` seals the delta window into a PersistenceCrystal (ULID id; per-profile checkpoint_number minted
  highest+1)"
  after:  a checkpoint also carries its line's id; its number counts in that line, from 1. A line begins with an empty
          record: when a program starts, with a new profile, and after `clear_profile`.
- "`load_checkpoint(id)`: the target's same-profile chain detaches under the system lock"
  after:  the checkpoints of that line, up to the one asked for, and nothing another run saved beside them (#510). After
          a load, the program records its whole world again, in a line of its own.
- "`verify_checkpoint_chain(profile)`": reports on the line of the profile's newest checkpoint.

## Interface and record format
- "CURRENT "5.1.0"" -> "5.2.0", one more key. A checkpoint without it, for example from a database, loads as before.
  Older readers of the same format still read the new ones.

## State, lifecycle and cleanup
- No new owner. Checkpoints and formations are deleted only by a call made for it, and by the checkpoint limit.

## Failure modes
- A save that fails raises, and names the folder and `MELDER_HOME`.
- An automatic checkpoint that can't be written is logged and fails no change. Today a late bind raises the folder's
  error although the spell is bound.
- A start that loads the newest checkpoint of a shared profile gets the newest save of any program in it; when it can't
  build that, it stops with an error that says to name a profile or set `MELDER_HOME`. *Draft in the design, not
  signed.*
- Checkpoints saved under the package stay there and aren't found any more (D69); the release note says where.

## Dependencies and order
- After `StorageFolders`. One build covers #506, #509, #510 and #511.

## Validation
- Save, restart and save again, four starts in a row; a restart with a database; two programs in one profile; a
  read-only data folder with automatic flushing on.

## Open
None. "Made last" goes by the time each checkpoint carries (`created_at`, to the microsecond), then by its number;
between processes that is the computer's clock. `verify_checkpoint_chain` names that checkpoint in its report, and
`CrystallizerBootstrap` loads exactly the one checked. A checkpoint's number counts in its line and comes from the
profile, so it no longer starts again when older ones drop out of memory (melder_0, 2026-12-28).
