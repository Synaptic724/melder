<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the whole

- **From:** commit 5a8235f82 (Melder 0.2.8361). Not built.
- **Built from:** the plan in part 2 of #515 and the sentence of its part 3, signed off by the owner on 2026-12-29.
- **Design patch:** `architecture_design_patch.md`, in this folder.

Allowed by the design patch: "A class from the file that was started is built again when a program of that file name
runs, and the class is there. Where there is no file, as in a notebook, the class name alone counts. Otherwise the load
names both programs, says to name a profile or to set `MELDER_HOME`, and builds nothing" and "A worker process counts
as the program that started it".

## Scope and non-goals
- Scope: the preflight check of a class that was saved from `__main__`, and the name under which a worker saves.
- Not: classes in a module of their own; importing anything during the check; the rest of the loader.

## Changed components
`component_patch_crystal_preflight.md`.

## Before and after (`src_architecture.md`)
- "Programs that share a profile still share its folder and limit, and a start that can't build another program's
  newest world refuses and says to name a profile."
  after: the same, and a program of one file is built again by the program of its file name, a worker of it included.

## Invariants
- MUST: nothing is imported by the check, and nothing is built when it refuses.
- MUST: classes in a module of their own behave as today.

## Migration, rollback, validation
One commit. Each row of the plan's table with real programs in processes of their own; lessons 24, 27 and 38 run as
scripts. Not run here.

## Tickets
#515.

## Unknowns
In the component patch.
