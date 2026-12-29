<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: CrystalLoaderSystem: what a load may build over, and what a failed one takes back

- **From:** commit 480819601 (Melder 0.2.8357). Not built.
- **Built from:** the plan in part 2 of #499, approved by the owner on 2026-12-29; it covers #517.
- **Design patch:** `architecture_design_patch.md`, in this folder.

Allowed by the design patch: "A load never builds over something that is there. When anything that it brings is taken, or
when it brings a Nexus or a MutationResearch and one is active, it refuses, names each of them, and builds nothing" and
"What is free loads, also a saved conduit into a live frame. A load that fails takes back all that it has built, and ends
nothing else".

## Purpose and boundary
Unchanged. One check, in a new file beside `load_admission.py`, which holds nothing after it has answered; the two
checks of `load_admission.py` (saved frames, names) go into it.

## Behavior (`src_components.md`)
- "A saved frame whose name a live frame has is refused with a RuntimeError from `restore_formation` before anything
  is built, with or without skip_existing"
  after: every load, once the record is read together and before it builds anything, looks whether something of the
  same name or kind is there: a frame, empty or not; a conduit or named lesser conduit of that name in that frame; a
  cluster of that name in that frame; a class, function or object bound anywhere in the program, or its address in that
  frame; a loaded module of an agent's with other code; an active Nexus or MutationResearch. It refuses, names each
  and how to clear it, and builds nothing. Where ids count for each frame, a class bound in another frame isn't in the
  way. A Spellbook, a link, a contract and an index have no name of their own.
- stays: "skip_existing reports a lost colliding name and creates a new unnamed scope"; it is for names only, so a
  class that is bound already is refused with it, too.
- "Restore stage 4 (`RestoreEngine._replay_nexus`) deactivates an ACTIVE live Nexus before activating the reloaded
  configuration" and "which deactivates an active root, configures it anew and replaces every set"
  after: goes; neither is replaced.
- "nexus (reload verb + public enable + lifecycle replay)" and "_replay_mutation_research = BUILD stage (...) an
  ALREADY-ACTIVE root deactivates first - live-world loads under the LoadGate"
  after: the stages stay; they run only where nothing is active.
- "Failure = reverse-order teardown + chained RuntimeError."
  after: the teardown ends what the load has built, its frames included, and only switches Nexus and MutationResearch
  off again. Nothing else is ended.

## Interface and failure modes
- new: the refusal, a RuntimeError that lists everything in the way.
- goes: a checkpoint reporting "complete" after building into a live frame; a failed load that leaves an empty frame or
  ends the program's Nexus or MutationResearch.
- breaks: a program that ends a root and loads it back in the same process cleans its frame up first, and deactivates a
  Nexus or MutationResearch that was saved with it. A checkpoint beside a root of one's own in the same frame is refused.

## State, lifecycle, ordering
No new owner. The check comes after the record is read together and before any replay. A load still holds its claim,
so other threads' transactions wait. Something that another thread creates by name meanwhile makes the load fail.

## Same line elsewhere
Nexus ("An active `Nexus` keeps its installed policy object"): unchanged, only the restore's exception goes.
MutationResearch: its line about who writes its sets.

## Validation
Each row refused, with the live world unchanged; what is free loads; a failed load leaves nothing. About six tests
that say the opposite today change, and lessons 24, 27 and 38.

## Unknowns
1. A saved conduit or cluster into a live frame: the plan says it loads. Does the report still say that the live frame
   kept its posture (`live_frame_posture_kept_recorded_posture_skipped`)?
2. After a failed load, does the switched-off MutationResearch still hold the research sets that the load had put in?
