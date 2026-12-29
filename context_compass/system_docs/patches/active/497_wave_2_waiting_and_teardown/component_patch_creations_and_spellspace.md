<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Creations and SpellSpace

- **From:** commit 7ac866b23 (Melder 0.2.8355). Not built.
- **Built from:** the plan of wave 2 (#497), all five points, approved by the owner on 2026-12-29.

Allowed by: "A conduit that ends for good closes the spell spaces that other threads hold, and a later use raises.
Those of a child that goes back to its pool end when their thread leaves them."

## Behavior (#481, #474)
- new: in a dynamic world, a meld in a space holds a ticket at the gate of its root conduit from the lookup to the
  end, as a meld through a conduit does. So a notch waits for it, and it waits for a notch, also for spells that the
  notch doesn't touch (D17). Automatic worlds pay nothing.
- new: a conduit that ends for good closes the spaces that other threads hold; a later use raises and says that the
  space has ended. Those of a child that goes back to its pool end when their thread leaves them.

## State, lifecycle, ownership
- new: the `SpellSpacePool` remembers the spaces that it has made, and forgets each one when it ends. It owns that
  record.
- stays: the lease flag, the retention of the pool (baseline 20, up to 256).

## Failure modes
- goes: a space meld failing beside a notch, and the internal `AttributeError` of a space held by another thread.

## Ordering, validation
A space meld by id in a dynamic world: about 0.1 µs more. Tests: melds in spaces beside notches; spaces of another
thread at a root's end. Unknowns: none of its own.
