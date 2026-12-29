<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Meld: spells that need a spell space

- **From:** commit 9369399a4 (Melder 0.2.8362). Not built.
- **Built from:** the plan of wave 4 on #497, approved by the owner on 2026-12-29, without a look at each give-back.

Allowed by the plan: #413 is a plain repair; #471 is covered by the signed design of Binding Pipeline (case 16).

## Purpose and boundary
Unchanged. The meld path keeps its steps and its lock (D18).

## Behavior (`src_components.md`)
- "The refusal reads a flag that only a spell which nothing else is built on gets; on any other such spell the meld
  ends with an internal AttributeError (run, GitHub #412)."
  after: goes; phase 5 marks every spell that needs a spell space, also one that something is built on and one that
  only takes such a thing, and each is refused with "must be built from a spellspace".
- "`ConduitMeld.meld`, `meld_existing_spell` and `describe_live_creation_status` refuse it before any lookup of stored
  objects"
  after: `ConduitMeld.meld` looks at the mark after the check that is owed, not before it, so the first meld after a
  change checks again and works or names the real reason; `has_live_creation` and `describe_live_creation_status` ask
  the mark only when no check is owed.

## Validation
The plan's two rows, with the wider cases; warm melds timed beside the old version.

## Unknowns
1. The documents name #412 where the plan names #413. To be checked while merging.
