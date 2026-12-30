<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: the owed structural recheck reads the owner's Book (#580)

- **From:** commit 30ab64e55 (Melder 0.2.8389). Not built.
- **Built from:** the plan, impact findings and the architect's check in the comments of #580, approved by the owner
  on 2026-12-30.

## Behavior (`src_architecture.md`: the meld-time validation gate)
- A borrowed spell that waits for its recheck is compiled from the Book of the conduit that owns it, whoever melds
  first. Until now it read the melder's Book, so a borrower's first meld failed and left the owner failing too.

## Boundaries
Only the recheck branch a warm meld never enters. For a conduit's own spells both Books are the same.
