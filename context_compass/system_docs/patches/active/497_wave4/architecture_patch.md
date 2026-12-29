<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the whole

- **From:** commit 9369399a4 (Melder 0.2.8362). Not built.
- **Built from:** the plan of wave 4 on #497, approved by the owner on 2026-12-29, without a look at each give-back.

## Scope and non-goals
- Scope: #413, #459, #461, #463, #471, #476, #480, #484, #486.
- Not: an ended child conduit that can still meld; the second refusal of a spell that doesn't say why; #409 and #411.

## Changed components
`component_patch_meld.md` (#413, #471), `component_patch_binding_pipeline.md` (#461, #463, #486),
`component_patch_creation_cache.md` (#484), `component_patch_conduit.md` (#480) and
`component_patch_managed_pools.md` (#459, #476).

## Before and after (`src_architecture.md`)
- new: the Aether makes and ends `InstalledPackages`, and each Book's digest borrows it (D64).

## Invariants
- MUST: D6 (an id is the code, and for an installed package its name and version), D18 (the meld path keeps its steps
  and its lock), D43, D49 (only Python's own library), D64.

## Migration, rollback, validation
Cache format 29, so every saved bundle is cold once. Some spell_ids change once (#463), only for a class that had the
wrong package. #461 can refuse a bind that worked. Each fault becomes a test that fails first. Not run here.

## Tickets
The nine of the wave; #464 and #519 are done.

## Unknowns
In the component patches.
