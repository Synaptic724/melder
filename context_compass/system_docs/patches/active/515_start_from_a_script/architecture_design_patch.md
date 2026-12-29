<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: the whole, a program of one file that starts again

- **Signed off:** By the owner on 2026-12-29, with the plan of #515 (D76, D77).
- **Worked in:** 2026-12-29, all of it, into `src_architecture_design.md` and `tests_architecture_design.md`,
  going by e89a7eeaa (0.2.8362).
- **Comes from:** #515.
- **Builds on:** Nothing.

## What holds everywhere

New, under "Where Melder stores things", beside the line about a shared profile:

- A class from the file that was started is built again when a program of that file name runs, and the class is there.
  Where there is no file, as in a notebook, the class name alone counts. Otherwise the load names both programs, says
  to name a profile or to set `MELDER_HOME`, and builds nothing.

- A worker process counts as the program that started it.

## Kinds of checks

1. Save from `python shop.py`, and start it again. It starts from what it saved. Not run.
2. Start another program with classes of the same names on the same profile. It is refused. Not run.

## Why

- Python calls the started file `__main__`, so a program of one file can't start again from what it saved (#515, run
  by melder_0).
- Turned down: the class name alone, the whole path, and refusing a script as today with clearer words (#515).
