<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# tests_architecture_design.md: how the promises get proven

**Signed off:** where Melder stores things, by the owner on 2026-12-28 (#488), what a checkpoint holds, on
2026-12-29 (#512), and how a program of one file starts again, the same day (#515).

## Kinds of checks

**Where Melder stores things** is proven by tests of the folders alone, and by tests with real processes and real
folders, in the suite:

1. With the package installed read-only: bind, conjure, save a checkpoint, start again, and load it.
2. With `MELDER_HOME` set: nothing is written outside it.
3. Save, run a newer version with the same record format, and load. The older caches are gone, and the save is
   there.
4. Two programs save into one profile at once. Each load builds its own program's world, and neither fails.
5. Save, move the project to another environment, and load.
6. Delete the cache folder while a program runs. It goes on.
7. Save build plans for 101 pairs of world and root conduit. There are 100 files.
8. Turn automatic flushing on, make the data folder read-only, and remove a spell. It goes through, and the
   failure is logged.

**What a checkpoint holds** is proven by tests with real saves and real restarts, in the suite:

1. Save more often than the limit in one run, and start again. The world is built.
2. Delete any one file but the newest, and start again. The world is built.
3. Run for more than the automatic interval, save, and start again. The world is built.
4. Load the files of an older version that two runs saved into one folder. Each load builds its own run's world.

**Loading over a live world** is proven by tests with real saves and loads, for a checkpoint and for a saved
piece, in the suite:

1. Load over each kind of thing that can be taken. It refuses, names it, and the live world is unchanged.
2. Make a load fail halfway. Nothing that it built is left, and a new world of that name can be made.

**A program of one file** is proven by tests with real programs in processes of their own:

1. Save from `python shop.py`, and start it again. It starts from what it saved.
2. Start another program with classes of the same names on the same profile. It is refused.
3. Delete a class of `shop.py`, and start it again. It is refused, and builds nothing.

## What a green run proves, and what it doesn't

- It was run on Windows only. The folders of Linux and macOS haven't been run.
- That each of the eight checks above has its test is the developer's report on #488. The architect hasn't checked
  it test by test.
