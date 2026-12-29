<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: the whole, a checkpoint loaded where a world is alive

- **Signed off:** Not yet. This is a draft.
- **Worked in:** Nothing yet.
- **Comes from:** #499. It changes the last sentence of D37.
- **Builds on:** Nothing.

## What holds everywhere

| Today | What it will say |
| --- | --- |
| A recorded mode that doesn't fit the live world is reported, and the live one stays. This holds for a saved conduit and for a checkpoint (D37) | It holds for a saved conduit only |
| A whole saved world is loaded only where no world of its name exists (D65) | A saved frame is loaded only where no frame of its name exists. A checkpoint also uses an empty frame of its name that has the saved settings. Otherwise it names each frame that's taken, and builds nothing |

## Kinds of checks

1. Load a checkpoint over a frame with a root, with a bound spell and no root, and with other settings. Each is
   refused, and nothing is built. Not run.
2. End the root, and load into the empty frame. It loads. Not run.

## Why

- A load over a live frame says "complete" and builds a mix of two worlds (#499, run by melder_0).
- Turned down: loading all the same with a note in the report, and cleaning up an empty frame to build it anew (#499).
