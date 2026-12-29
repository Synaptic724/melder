<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the restart, as a flow

- **From:** commit a64c4f24d (Melder 0.2.8355). Not built.
- **Built from:** the plan in part 2 of #512, all six points, signed off by the owner on 2026-12-29.
- **Design patch:** `architecture_design_patch.md`, in this folder.

## Why this file
A start can go two ways and fail in several (component_patch_crystal_loader_system.md).

## Control flow
1. Activate, select or create the profile, attach the database.
2. Find the newest checkpoint of the profile, in the folder and in the database.
3. None: the program starts empty.
4. Read that one. Format 6.0.0: load it. Nothing else is read.
5. Older format: read every checkpoint of the profile, check the chain of the newest line, refuse if broken, load.

## Edge and error behavior
A load is all or nothing, as today. Whether an unreadable newest file makes the start fail or take the one before it:
the plan doesn't say; today an unreadable file fails the reload.

## Invariants
Step 4 needs no other file. A start repeated on the same folder builds the same world.

## Non-goals
No conversion of old files; no change to what a load builds.

## Validation focus
Folder only, database only, both; an old newest file beside new older ones and the reverse.
