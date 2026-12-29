<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the preflight check of a class from the started file

- **From:** commit 5a8235f82 (Melder 0.2.8361). Not built.
- **Built from:** the plan in part 2 of #515 and the sentence of its part 3, signed off by the owner on 2026-12-29.
- **Design patch:** `architecture_design_patch.md`, in this folder.

Allowed by the design patch: "A class from the file that was started is built again when a program of that file name
runs, and the class is there. Where there is no file, as in a notebook, the class name alone counts. Otherwise the load
names both programs, says to name a profile or to set `MELDER_HOME`, and builds nothing" and "A worker process counts
as the program that started it".

## Purpose and boundary
Unchanged.

## Behavior (`src_components.md`)
- The preflight set and the hydration row (`preflight/hydration_strategy.py`): new, "today a class saved from
  `__main__` is refused as not importable, also by the program that saved it"
  after: for such a class the row asks two things and imports nothing: does the program of the same file name run (the
  name of the file, `shop` for `shop.py`; a package started with `-m` is known by its folder; with no file, as in a
  notebook, there is nothing to compare), and is the class there? Either failing is a blocker, one for each class,
  naming both programs and saying to name a profile or set `MELDER_HOME`.
- SpellCrystal: what a worker saves under `__mp_main__` is written down as `__main__`, so every start of the program
  can load it. A class has another spell_id in a worker, and the load translates it.

## Interface and failure modes
new refusals, where a load was "complete" before: another program without these classes started with `-m` (today an
empty world with shortfalls), and another program with classes of the same names (today the shop's world filled with its
own classes). A program started with `-m` under another file name can't load what it saved under the old one.

## State, lifecycle, ordering
Nothing is held.

## Validation
The plan's table: the second start, a console or notebook, `restore_formation`, `-m`, workers both ways, a moved or
changed file, a load before the classes are defined, other programs.

## Unknowns
1. Where the saving program's name is recorded, and what an older record without it does. To be read from the code.
2. Not covered by the plan, written down as known limits: two programs whose files have the same name and classes of
   the same names; a package started with `-m` whose classes are in `__main__.py` can't load in a worker.
