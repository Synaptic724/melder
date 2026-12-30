<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: a room is live (#594)

- **From:** commit cb54bc7fc (Melder 0.2.8394). Not built.
- **Built from:** section 2 of #594 with its four proposals, approved by the owner on 2026-12-30, and the live-room part
  of `428_nexus_architecture/component_design_patch_nexus.md`.

## Behavior (`src_architecture.md`: the rooms, compiled access rules, projections)
- A room shows and allows what is published now: what is bound, linked or ended in its world is seen at the next read,
  in static rooms too, with no refresh.
- The lists are made when they're read and judged by today's rules; something new is judged as something that was there
  at the link.

## Boundaries
Public command and view names, the rules and how they combine, and the meld path outside rooms don't change. The access
rules that aren't built yet stay with their tickets (#425, #428, #590).
