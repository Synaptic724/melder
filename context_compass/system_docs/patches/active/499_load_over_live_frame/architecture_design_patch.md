<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: the whole, a checkpoint loaded where a world is alive

- **Signed off:** By the owner on 2026-12-29, with the plan of #499.
- **Worked in:** 2026-12-29, into `src_architecture_design.md` and `tests_architecture_design.md`, going by
  0b896ef26 and 72256d06a (0.2.8359).
- **Comes from:** #499, and the owner's rule of 2026-12-29: a load collides with nothing that is there.
- **Builds on:** Nothing.

## What holds everywhere

| Today | What it will say |
| --- | --- |
| A recorded mode that doesn't fit the live world is reported, and the live one stays (D37) | A load never builds over something that is there. When anything that it brings is taken, or when it brings a Nexus or a MutationResearch and one is active, it refuses, names each of them, and builds nothing |
| A whole saved world is loaded only where no world of its name exists (D65) | What is free loads, also a saved conduit into a live frame. A load that fails takes back all that it has built, and ends nothing else |

Taken means: a frame, a conduit or a cluster of that name, a bound class or address, or a module of that name
with other code.

## Kinds of checks

1. Load over each kind of thing that can be taken. It refuses, names it, and the live world is unchanged. Not run.
2. Make a load fail halfway. Nothing that it built is left, and a new world of that name can be made. Not run.

## Why

- A load over a live frame says "complete" and builds a mix of two worlds (#499, run by melder_0).
- Turned down: using an empty frame that has the saved settings, and keeping a live Nexus or MutationResearch with
  a note in the report (#499).
