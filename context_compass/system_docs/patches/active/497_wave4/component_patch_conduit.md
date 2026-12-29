<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Conduit: an ended child opens nothing

- **From:** commit 9369399a4 (Melder 0.2.8362). Not built.
- **Built from:** the plan of wave 4 on #497, approved by the owner on 2026-12-29, without a look at each give-back.

Allowed by the plan as a plain repair.

## Behavior (`src_components.md`, the Conduit component)
- new: `create_lesser_conduit` refuses on a child that has ended and is back in its pool, unnamed ones too, and says
  that this conduit has ended (#480). Today it opens a child and gets itself, and the next `cleanup()` raises.

## Unknowns
1. An ended child conduit can still meld. Left out on purpose by the plan; written down as known.
