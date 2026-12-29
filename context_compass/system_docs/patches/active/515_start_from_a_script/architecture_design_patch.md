<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: the whole, a program of one file that starts again

- **Signed off:** By the owner on 2026-12-29, with the plan of #515 and the rule for a class that is gone (D76).
- **Worked in:** Nothing yet.
- **Comes from:** #515.
- **Builds on:** Nothing.

## What holds everywhere

New, under "Where Melder stores things", beside the line about a shared profile:

- A class from the file that was started is built again when a program of that file name runs, and the class is there.
  Where there is no file, as in a notebook, the class name alone counts. Otherwise the load names both programs, says
  to name a profile or to set `MELDER_HOME`, and builds nothing.
- When the file is also at the path that it was saved from, a class that is gone is left out and named, and the
  rest loads. When none of the classes is there, nothing loads.
- A worker process counts as the program that started it.

## Kinds of checks

1. Save from `python shop.py`, and start it again. It starts from what it saved. Not run.
2. Start another program with classes of the same names on the same profile. It is refused. Not run.
3. Delete a class of `shop.py`, and start it again from the same path. The rest loads, and the report names the
   class. Not run.
4. Do the same with `shop.py` moved to another folder. It is refused, and builds nothing. Not run.

## Why

- Python calls the started file `__main__`, so a program of one file can't start again from what it saved (#515, run
  by melder_0).
- Turned down: the class name alone, the whole path, and refusing a script as today with clearer words (#515).
