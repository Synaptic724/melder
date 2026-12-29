<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Managed Spell Pools: the surplus and the double give-back

- **From:** commit 9369399a4 (Melder 0.2.8362). Not built.
- **Built from:** the plan of wave 4 on #497, approved by the owner on 2026-12-29, without a look at each give-back.

Allowed by the owner's choice on point 1: no look at each give-back.

## Behavior (`src_components.md`, Component: Managed Spell Pools)
- the step that closes surplus objects: new, the count never falls below the number of idle ones (#459). An object
  built with an `override` doesn't count while it's out; once it's back, the pool can lend out more than its limit one
  time; when those come back, the surplus is closed, and the limit holds again.
- #476: no code. A release is trusted, and an object given back twice is idle twice; give each object back once, which
  a lease does by itself.

## Unknowns
None.
