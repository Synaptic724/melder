<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Conduit Runtime (Normal and Lesser), with its creation gates

- **From:** commit 7ac866b23 (Melder 0.2.8355). Not built.
- **Built from:** the plan of wave 2 (#497), all five points, approved by the owner on 2026-12-29.

## Purpose and boundary
Unchanged.

## Before and after (`src_components.md`)
- "`CreationGate` uses an internal RLock and Event to block/unblock meld calls and a per-gate ticket deque for active
  meld tracking and close-and-drain."
  after: a thread that is inside a gate already gets in again while the gate is closed (#473). A door notes its gate
  in a local variable once it was let in; only a thread that would have to wait looks for it.
- "Gate meld execution per conduit via `CreationGate` and register gates in the lineage `CreationGateController` for
  bulk enable/disable and close-and-drain."
  after: stays; a gate that has ended is passed over, so no other gate of the lineage stays closed (#479).
- "A root's teardown closes its gates terminally (...) then waits under one deadline of one second"
  after: the links end first; then, before the Book takes its spells apart, the root also lets the checks end that
  began earlier. Melds and checks share the one second (#415).

## Interface and failure modes
- new: a change that would have to wait for the meld that it's made from raises at once, and the error says why and
  what to do: `notch_spell`, `upgrade_to_normal` of that conduit, a cluster's `unelect_leader`, and giving an existing
  conduit a new Spellbook. Allowed by: "A change made from inside a constructor that would have to wait for that meld
  raises at once, and the error says why."
- goes: that wait of 30 s and its failure; two threads waiting for each other when a constructor only melds.
- new: a transaction that any `BaseException` leaves (`transaction()`, `notch_spell`, the other direct calls) ends as
  failed, and the interrupt goes on (#483).

## State, lifecycle, ordering
No new owner. The waiting change looks every millisecond whether the melds have ended.

## Validation
A meld inside a constructor during another thread's notch; an interrupt in each kind of transaction.

## Unknowns
1. Does "gets in again while the gate is closed" also hold for the terminal close at a root's end? Today a meld that
   reaches such a gate is refused.
2. The error types of the new raises.
