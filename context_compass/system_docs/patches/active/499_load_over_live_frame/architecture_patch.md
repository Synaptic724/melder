<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the whole

- **From:** commit 480819601 (Melder 0.2.8357). Not built.
- **Built from:** the plan in part 2 of #499, approved by the owner on 2026-12-29; it covers #517.
- **Design patch:** `architecture_design_patch.md`, in this folder.

Allowed by the design patch: "A load never builds over something that is there. When anything that it brings is taken, or
when it brings a Nexus or a MutationResearch and one is active, it refuses, names each of them, and builds nothing" and
"What is free loads, also a saved conduit into a live frame. A load that fails takes back all that it has built, and ends
nothing else".

## Scope and non-goals
- Scope: the admission of a load (checkpoint and saved piece), and what a failed load takes back.
- Not: a start in a new process, a bind, a conjure, a meld; the Aether's own settings, which stay the live ones.

## Changed components
`component_patch_crystal_loader_system.md` (with the lines elsewhere that say what a load does to Nexus and
MutationResearch) and `code_description_patch_crystal_loader_system.md`.

## Before and after (`src_architecture.md`)
- "restore stage 4 deactivates an active Nexus before activating the reloaded configuration, as stage 3 does for
  MutationResearch" -> goes: a load that brings one while it is active is refused.
- "a saved frame loads only where no frame of its name exists (0.2.8347, GitHub #416; ...)"
  after: the same for everything that a load brings, checkpoint and saved piece alike.
- "A recorded frame posture a load does not apply is reported, and the live one is kept (...)"
  after: a load that brings a frame that exists is refused. For a saved conduit into a live frame, see Unknowns.

## Invariants
- MUST: a refused load builds nothing and leaves the live world unchanged.
- MUST: after a failed load, nothing that it built is left, and nothing else has been ended.
- MUST: with nothing alive, a load works as today and takes no longer.

## Migration, rollback, validation
One commit; no stored data changes. Each row of the plan's table as a test, for a checkpoint and for a saved piece; a
failed load and then a new world of the same name. Not run.

## Tickets
#499 with #517; D65 and the last sentence of D37 give way to the design's sentence.

## Unknowns
In the component patch.
