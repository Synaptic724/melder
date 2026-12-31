<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: the whole, the installed packages that a saved class names

- **Signed off:** By the owner on 2026-12-29, with the plan of #530 and #538 (D81, D82).
- **Worked in:** Nothing yet.
- **Comes from:** #530 and #538.
- **Builds on:** Nothing.

## What holds everywhere

- A saved class names each installed package that its modules import, with its version (D81).
- An installed package that can't be read stops no bind. A warning names it, and a class from it counts with an
  unknown version (D82).

## Kinds of checks

1. With the default settings, save a class of your own that imports an installed package. Its record names the
   package and its version. Not run.
2. Break one installed package's list of files, and bind a class from another. It's bound, and one warning names the
   broken package. Not run.
3. Bind a class from the broken package. It's bound, and counts with an unknown version. Not run.

## Why

- Since 2026-07-19 the record was to name what the modules import; only the modules that are read got it (#530).
- One unreadable package ended the bind of another with an error that named neither (#538, run by melder_0).
- Turned down: an error that names the broken package, which would stop a bind that has nothing wrong.
