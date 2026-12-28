<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: Crystallizer, where checkpoints are written

- **Signed off:** Not yet. This is a draft, and it's parked: the owner deferred #488 on 2026-12-28.
- **Worked in:** Nothing yet.
- **Comes from:** #488, which the owner asked on 2026-12-28 to have addressed.
- **Builds on:** Nothing.
- **What is built:** Checkpoints are written today, only under the installed package. The setting isn't built.

## The entry, for a part that has none

- **Job:** Records the structure of a world as plain data, and builds it again. This entry covers only where its
  checkpoints are written and read. The rest of the part has no design yet.
- **Promises:**
  - The folder for checkpoints can be set in the Crystallizer's configuration, with `with_checkpoint_root_path`,
    before the Crystallizer is activated (*proposed*).
  - It takes an absolute path, anywhere the program may write. A relative path is refused, because it would depend on
    where the program was started (*proposed*).
  - Without the setting, checkpoints go where they go today, under the installed package (*recovered*).
  - Writing, reading, listing and removing checkpoints all use the same folder (*proposed*).
  - Setting a folder moves nothing. Checkpoints that were written before stay where they are, and aren't found under
    the new folder (*proposed*).
  - There is one Crystallizer for the process, and so one folder for all worlds (*recovered*).
- **What people see:** When the folder can't be written, the call that writes raises, and names the folder and the
  setting (*proposed*). Today, it raises the file system's own `OSError`. With automatic flushing on, which is off by
  default, the error can come out of the change that set off the checkpoint, such as the removal of a spell (both
  read, not run).
- **Always holds:** A checkpoint is written whole or not at all (*recovered*).
- **Used by, and uses:** Used by whoever activates the Crystallizer, by the calls about checkpoints, and by loads.
  Uses its configuration, and the caller's own storage when one is set, which gets the checkpoint after the local
  write. So a local write that fails also stops the upload (read, not run). Writing only to the caller's storage
  isn't part of this change.
- **Threads** (D62, D63): any thread may flush and read. The writes are made one at a time (*recovered*).
- **Cleanup** (required in everything, D57 and D64): each thing releases every reference that it holds when its owner
  ends it.

  | What | Who owns it and calls its cleanup | Threads | When it's released, and what it lets go of |
  | --- | --- | --- | --- |
  | The store of checkpoints | The part of the Crystallizer that manages its records | One for all, with its own lock | With the Crystallizer. It holds only its lock |
  | The folder setting | The Crystallizer's configuration | Read only, once the configuration is frozen | With the configuration |

- **How we'll know:** "Its checks", below
- **State:** Built, apart from the setting.
- **Made with:** `contracts/a_package_for_others`, `domain/responsibility_driven`, `principles/information_hiding`,
  `deployment/modular_monolith`, `concurrency/structured_concurrency` and the free-threading page of `concurrency`,
  as the whole system (D59, D61, D63).
- **Details:** None.
- **Why:** #488. A program that runs from a read-only install can't write a checkpoint today.
- **Still open:** Parked. The owner is open to an environment variable that holds one path, to be defined well
  (2026-12-28). When #488 is taken up again, this draft is rewritten: it covers checkpoints only, and misses
  formations. The ideas are on the ticket, and two questions are at the end of `src_architecture_design.md`.

## How it works

Read at Melder 0.2.8350, and not run.

- A checkpoint is one file for each id, in a folder for its profile, under the cache folder of the installed package.
- A write goes to a temporary file first, and then takes the place of the file in one step.
- A flush writes one checkpoint of the ledger, or all of them. After the local write, each one is uploaded to the
  caller's own storage, when one is set and allows uploads.
- Automatic flushing is off by default. When it's on, a structural change can set off a checkpoint, at most once in
  the set number of minutes, and the checkpoint is flushed in the same call.

## Its checks

1. Set a folder outside the package, activate, and flush. The file is there, and nothing was written under the
   package. Not run.
2. Without the setting, flush. The file is where it is today. Not run.
3. Configure a relative path. It's refused. Not run.
4. Make the folder read-only, and flush. It raises, and names the folder and the setting. Not run.
5. Install the package read-only, set a writable folder, flush, restart, and load. The checkpoint is found. Not run.
6. Set the folder after the Crystallizer is active. It's refused. Not run.
