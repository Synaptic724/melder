<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the end of a registered Rift

- **From:** commit 752c68028 (Melder 0.2.8364). Not built.
- **Built from:** the plan of wave 5 on #497, approved by the owner on 2026-12-29 with all four recommendations.

## Why this file
Ordering, a timeout and a retry decide what is left.

## Control flow
1. Drain the Rift's gate.
2. Take it off the registry, with its name, gate and frame counts.
3. Mark it.
4. End the frames that Nexus made and that nobody uses any more.
5. Clean its state.

## Edge behavior
A drain that times out raises; the room stays registered with its gate closed, and either call can be repeated.

## Validation focus
Both calls, with threads inside; a timeout and then a repeat; the last room of a Nexus frame.
