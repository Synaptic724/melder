<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: PersistenceSystem, with PersistenceProfile, PersistenceCrystal and RecordVersion

- **From:** commit a64c4f24d (Melder 0.2.8355). Not built.
- **Built from:** the plan in part 2 of #512, all six points, signed off by the owner on 2026-12-29.
- **Design patch:** `architecture_design_patch.md`, in this folder.

Allowed by the design patch: "Each checkpoint holds the whole world, and a load needs no other file. Checkpoints of
older versions hold only what changed, and load as before, with those before them in their line."

## Purpose and boundary
The record in memory: profiles and the checkpoint ledger. Unchanged: it calls nobody.

## Before and after
- "Twins are pure-data crystals (...) recorded replace-on-emit into the ACTIVE PersistenceProfile with an
  insertion-ordered journal (sequence, kind, key)." and "`PersistenceProfile`: (...) the emission journal +
  checkpoint mark."
  after: recorded replace-on-emit. There is no journal, so nothing grows for as long as the program runs.
- "Capture (`capture_segment_since`): full current twins for identities journaled since the mark; (...) tombstone kinds
  carry synthetic removal payloads; state switches (nexus/MR) journal their flips."
  after: a capture takes the whole record. What hasn't changed since the checkpoint before is shared, not copied.
- "`create_checkpoint` seals the delta window into a PersistenceCrystal"
  after: it seals the whole world.
- "`verify_checkpoint_chain(profile)` - read-only fold-safety verdicts"
  after: it matters only for checkpoints of an older format.
- "`clear_profile` resets one profile's content, journal, mark, and state switches in place" -> without journal and mark.
- "PersistenceProfile.remove_conduit_crystal journals conduit_removed" and "a quiet world journals nothing and mints
  nothing" -> it records the removal; a quiet world mints nothing.
- "CURRENT "5.2.0"" -> "6.0.0".

## Interface
- A checkpoint's description no longer has `sequence_range` or `journal_entry_count`.

## State and lifecycle
- new: checkpoints share payloads, which are plain values. The profile makes a payload once and keeps the current
  ones until something changes, or until it is cleared or cleaned up. A checkpoint holds those it was made with and
  lets go of them in its cleanup. Nothing has to be ended.
- must hold: ending a checkpoint, or the profile, leaves every other checkpoint whole; whoever reads a checkpoint gets
  a copy.
- stays: "Ledger retention = `max_persistence_crystals` (FIFO dropout)".

## Failure modes
- An older Melder refuses a 6.0.0 record, and its error says to upgrade.

## Dependencies and order
None new. Recording a change gets a little cheaper; a checkpoint costs more (the plan: 300 spells, 1.1 ms to 5 ms).

## Validation
A world after many changes and removals is the same as with the parts; ending one checkpoint leaves the others whole.
About 35 tests in 12 files name the window, the journal or the format, and change.

## Unknowns
1. Which of `sequence_range`, `journal_segment`, `line_id`, `checkpoint_number` a 6.0.0 item still carries. Outside
   stores receive these keys.
2. What `verify_checkpoint_chain` answers for a whole checkpoint (verdict, `last_checkpoint_id`).
4. RecordVersion also stamps formation records and emission envelopes. As planned they become 6.0.0 too, and an older
   Melder refuses them although their shape didn't change. Is that meant?
