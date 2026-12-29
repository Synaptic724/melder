<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the whole

- **From:** commit 752c68028 (Melder 0.2.8364). Not built.
- **Built from:** the plan of wave 5 on #497, approved by the owner on 2026-12-29 with all four recommendations.

## Scope and non-goals
- Scope: #402, #423, #424, #492, #494, #495.
- Not: how Crystallizer, Nexus and the frame report their own refusals in a bind or notch (question 1 of #398); a Rift
  choosing its access set (#427).

## Changed components
`component_patch_nexus_access.md` (#423, #424), `component_patch_rift_end.md` with
`code_description_patch_rift_end.md` (#495), `component_patch_conduit_cluster.md` (#494),
`component_patch_research.md` (#402) and `component_patch_aether_caches.md` (#492).

## Before and after (`src_architecture.md`)
- "Sequence: Bind Spell": a bind that research refuses still goes to its end; the refusal is raised at the outermost
  end of its window.
- "Rift teardown" and "Rift target attachment": one step ends a registered Rift; no copy of "default".
- "Cluster team store": a cluster ends itself; a refused unelect leaves everything as it was.
- Failure modes: the new errors of the component patches.

## Invariants
- MUST: a refused unelect, or a drain that times out, leaves what was there.
- MUST: rules that are in use stay in use when a later step fails, and the error says so.

## Migration, rollback, validation
One landing. Each row of the plan's tables as a test that fails first. Not run here.

## Tickets
The six of the wave; #427 and question 1 of #398 stay open.

## Unknowns
The names of new internal methods can change while melder_1 builds; the hand-over names them.
