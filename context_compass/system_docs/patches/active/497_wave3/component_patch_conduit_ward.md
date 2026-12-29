<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: ConduitWard: what the end of a link drops, and which links end

- **From:** commit 5839ec538 (Melder 0.2.8357). Not built.
- **Built from:** the plan of wave 3 on #497 (#403, #404, #405, #414, #458, #468, #478), approved by the owner on
  2026-12-29, and D71. No signed design patch; the drafts in 437 and 438 are the architect's.

## Purpose and boundary
Unchanged.

## Behavior (`src_components.md`, "Component: ConduitWard and Contracts")
- "a sever (on each side that borrowed) and a remove-all (on the side that asked) name none, so they reach every
  SpellContract consumer of that Book, whichever lender it borrows from"
  after: a link knows what was borrowed over it; its end, and a remove-all, drop only the consumers of those addresses.
  A consumer of another lender stays the same object, and is closed at the borrower's end. Taking back a parked
  version drops the same way.
- "A root's own end severs its links before it empties its store, so its SpellContract consumers aren't disposed there
  either: OPEN FINDING, GitHub #403." and "Not kept today: the links end before the conduit's store does (#403; ...)"
  after: a conduit that is ending drops nothing when its links end, and neither does one whose whole frame is ending.
  Its store closes each of them once, while what it borrowed is still open. The order of the end stays.
- new (the documents don't say which links a release ends; today it ends every empty one): a release of a root spell
  ends only links that it has taken something from and thereby emptied.
- new (the same for a failed pull): a pull with dependencies remembers which links were there before, and takes back
  only those that it made. When a dependency can't be added, its entry goes again. A link that was there before stays,
  also the one to the lender itself.

## Interface and failure modes
No new call, no new error. A failed pull leaves the links as they were.

## State, lifecycle, ordering
A contract holds what was borrowed over it, as today; no new owner and no new lock.

## Same line elsewhere
`src_architecture.md`, the revalidation marks of a sever; "an empty contract is a live link with nothing shared" stays.

## Validation
Cases 1 to 3, 16 and 21 of the ward's draft as far as they concern these tickets; a lender and its borrower ending at
the same moment. One existing test says the opposite of the failed pull and changes.

## Unknowns
1. Does a sever still mark every SpellContract consumer of the Book for revalidation, or only those of what left? The
   plan speaks of what is dropped.
