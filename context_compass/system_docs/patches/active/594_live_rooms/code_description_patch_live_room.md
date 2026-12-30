<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Code description patch: threads and kept answers (#594)

- **From:** commit cb54bc7fc (Melder 0.2.8394). Not built.
- **Built from:** section 2 of #594 with its four proposals, approved by the owner on 2026-12-30, and the live-room part
  of `428_nexus_architecture/component_design_patch_nexus.md`.

## Threads
No read takes a record's lock. A record keeps its published values after its cleanup, and a cleared record is treated as
gone. (The plan said a read holds the record's lock; the build differs, approved by the owner on 2026-12-30.)

## Kept answers
A judged answer is kept until its record is replaced or the rules change. Judging one spell for views and commands took
about 12 µs, so judging 1,000 spells at every listing would cost about 12 ms.

## Checks
The design's checks (live, scope, judged, gone, rules change, threads, cost) for the three room kinds where they apply,
in `tests/component/melder/aether/`. The cost check fits a call on one spell or conduit; a listing grows with what it
lists. The hidden half of "judged" waits for a rule that isn't built.
