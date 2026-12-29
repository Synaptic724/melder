<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: the whole, what a checkpoint holds

- **Signed off:** By the owner on 2026-12-29, with the plan of #512 (D70).
- **Worked in:** 2026-12-29, the whole page, into `src_architecture_design.md` and
  `tests_architecture_design.md`, going by commit ea734d3fd (0.2.8356).
- **Comes from:** #512. It changes what D67 says about a load.
- **Builds on:** Nothing.

## What holds everywhere

| Today, under "Where Melder stores things" | What it will say |
| --- | --- |
| A load follows one line of saves: the checkpoint that's asked for and those that it continues, and nothing that another run saved beside them | Each checkpoint holds the whole world, and a load needs no other file. Checkpoints of older versions hold only what changed, and load as before, with those before them in their line. |
| Not kept today: above the checkpoint limit, a save deletes the first checkpoint of its run, and the next start is refused | Goes. The limit, or a deleted file, takes only that one checkpoint |

- **Cleanup** (D64): what two checkpoints share in memory has one owner, and ending one checkpoint leaves it whole for
  the others.

## Kinds of checks

1. Save more often than the limit in one run, and start again. The world is built. Not run.
2. Delete any one file but the newest, and start again. The world is built. Not run.
3. Run for more than the automatic interval, save, and start again. The world is built. Not run.
4. Load the files of an older version that two runs saved into one folder. Each load builds its own run's world. Not run.

## Why

- A checkpoint's file holds only what changed, so one missing file makes a start impossible, which happens with the
  default settings after an hour (#512, run by melder_0).
- Turned down: parts with a whole checkpoint now and then, merging the oldest file into the next, and writing the
  missing ones along with the last (#512).
