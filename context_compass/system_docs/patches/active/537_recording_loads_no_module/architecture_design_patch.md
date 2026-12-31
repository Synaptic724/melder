<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: the whole, recording loads no module

- **Signed off:** By the owner on 2026-12-29, with the plan of #537 (D80).
- **Worked in:** Nothing yet.
- **Comes from:** #537.
- **Builds on:** Nothing.

## What holds everywhere

- Neither a bind nor the check before a load loads a module that the program hasn't loaded (D80).

## Kinds of checks

1. With recording on, bind a class whose method imports a module of the program inside its body. The module isn't
   loaded after the bind. Not run.
2. Load a checkpoint that is refused. The check has loaded no module of a saved class. Not run.

## Why

- To record what a class needs, Melder asked Python's own search, which loads the package first. That could end the
  program, or leave two threads waiting for each other (#537, run by melder_0).
- Turned down: recording only what is loaded, and loading a module and taking it out again (#537).
