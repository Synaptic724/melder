<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the end of a root, and getting into a gate again

- **From:** commit 7ac866b23 (Melder 0.2.8355). Not built.
- **Built from:** the plan of wave 2 (#497), all five points, approved by the owner on 2026-12-29.

## Why this file
Locks in a set order, a wait with a shared limit, and re-entry (#415, #473).

## Control flow: the end of a root
1. Leave the cluster and the Nexus record; close the gates, as today.
2. The ward ends each link under both wards' locks, in `sever_link`'s order, before its own lock; a link that arrived
   meanwhile sends it round once more.
3. Wait for the melds inside and the checks that began earlier, under one deadline of one second.
4. The Book takes its spells apart.

## Control flow: a gate
A door is let in and notes the gate in a local variable. A thread that would have to wait first looks through its own
calls for that note: found, a meld goes in again, and a change that waits for that meld raises.

## Errors and invariants
Past the second, the end goes on and logs, as today. No count for each thread at a gate. Lock order: ward, contract,
Book, as `sever_link`.

## Non-goals
Automatic worlds wait for no meld at a root's end, as today. A child going back to its pool waits for no other
thread's space.

## Validation focus
Forced orders: a link arriving during the end; a check running at the end; a constructor that notches and one that
only melds.

The order of steps 2 and 3 against the gate close is the plan's; the build's own order counts.
