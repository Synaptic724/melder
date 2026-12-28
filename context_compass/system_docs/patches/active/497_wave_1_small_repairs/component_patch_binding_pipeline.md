<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Binding Pipeline

- **From:** commit 8ed98db21 (Melder 0.2.8354). Not built.
- **Built from:** the plan of wave 1 (#497), with both proposals. The owner signed it off on 2026-12-28.

## State and cleanup (#489)
- before: "nothing calls `Scan.cleanup()`"
- after:  the caller of a scan cleans its `Scan` up when the scan ends, also when it fails.
- stays:  what a scan binds, in which order, and what it raises.

Validation: one test for each way in. No change: interface, failure modes. Open: none.
