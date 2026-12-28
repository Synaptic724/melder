<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: AR Runtime Surface (the static viewer)

- **From:** commit 8ed98db21 (Melder 0.2.8354). Not built.
- **Built from:** the plan of wave 1 (#497), with both proposals. The owner signed it off on 2026-12-28.

Allowed by: entry Nexus, "One place decides what a room may see, and every call goes through it".

## Behavior (#420)
- before: "Except the static room's own `clone` and `list_spell_source_ids_for_frame`: `StaticFrameViewer` isn't
          decorated, so they take no ticket and run no hooks, and nothing waits for them (run, GitHub #417; to be
          changed by #420)."
- after:  the sentence goes. Both calls take the gate's ticket and run the room's hooks, as every other viewer call.
- stays:  what they give back.

## Failure modes
- new: with the gate closed or the Rift gone, both calls are refused as the other viewer calls are.

Validation: a test for each call with the gate closed, and one that the hooks run. Open: none.
