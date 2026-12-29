<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: a transfer's checks and its way back

- **From:** commit 5839ec538 (Melder 0.2.8357). Not built.
- **Built from:** the plan of wave 3 on #497 (#403, #404, #405, #414, #458, #468, #478), approved by the owner on
  2026-12-29, and D71. No signed design patch; the drafts in 437 and 438 are the architect's.

## Why this file
An order of checks that decides whether anything has changed, and a failure that only shows while the spell moves.

## Control flow
1. The checks of today, then: the target is a root.
2. Before the transaction: no place is taken, for all versions and the dependencies that come along.
3. The transaction moves registries, stamps and objects as today.
4. The store looks once more as the objects arrive, because a meld on another thread may have finished meanwhile. A
   taken place raises then, the registered undo steps run newest first, and both sides keep their own object.

## Edge behavior and invariants
A refusal in 1 or 2 has changed nothing. A failure in 4 comes after the move has begun and is taken back; it is the one
case in which the transfer does not fail "before anything changes". A failed transfer leaves the target's own objects,
`many` ones included, alone.

## Non-goals
Nothing is closed, and no object is replaced.

## Validation focus
The race of step 4; an error from the move of the second of several versions.
