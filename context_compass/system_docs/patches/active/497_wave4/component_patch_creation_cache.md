<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the creation cache: a checksum at its end

- **From:** commit 9369399a4 (Melder 0.2.8362). Not built.
- **Built from:** the plan of wave 4 on #497, approved by the owner on 2026-12-29, without a look at each give-back.

Allowed by the signed design of Spellbook (case 17).

## Purpose and boundary
Unchanged.

## Behavior (`src_components.md`, Spellbook Core: release-bound creation cache, and the flow from a release change)
- new, generation 29: the file ends with a SHA-256 checksum of the rest. A file that doesn't match counts as
  unreadable: one warning, and the plans are built anew (#484). Today a damaged file can make `conjure` raise, or fail
  only at the first meld.

## Interface and failure modes
No new error. A damaged file takes the way of an unreadable one.

## Validation
Files with single bits changed; four tests that write a cache file by hand get the checksum.

## Unknowns
None.
