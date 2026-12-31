<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: a room's rules hold in every call

- **From:** commit 7c9a2239e (Melder 0.2.8389). Not built.
- **Built from:** part 2 of #419 (approved by the owner on 2026-12-29, the seven choices as proposed) with the
  architect's answer in part 3, and the access-rules design (`466_sort_the_design_docs/component_design_patch_nexus.md`,
  approved by the owner on 2026-12-30). Second landing: #419, #421, #425 and points 1 to 4 of #428.

## Behavior (`src_architecture.md`: the rooms, their access rules, and the known differences under #419 to #428)
- What a room's rules hide is out of reach of every call in that room: views (also over several worlds), commands,
  research commands and what gives out code. One gate says what a room may see, from the view rules of its worlds.
- Source code has a rule of its own. A hidden world closes everything below it. A rule that names one spell hides or
  closes that spell only. A denied member stands in no list, and no command reaches it.

## Boundaries
The meld path isn't touched. No protection against code that means harm: a live conduit a capability room hands out, and
room code in a codegen room (#338), aren't bound by the rules. Not covered: a Rift choosing its set of rules (#427).
