<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: Meld Resolution Runtime (#580)

- **From:** commit 30ab64e55 (Melder 0.2.8389). Not built.
- **Built from:** the plan, impact findings and the architect's check in the comments of #580, approved by the owner
  on 2026-12-30.

## Behavior (`src_components.md`: "Meld Resolution Runtime", "Meld Runtime Gating", "Flow: Meld-Time Validation Gate")
- `Meld._ensure_lineage_resolvable`: the structural recheck passes `spell._spellbook`, as every other step of that gate
  does. Lookups by name or id, loans and incident records keep using the melder's Book.

## Failure modes
Changed: where only the borrower has the missing provider, the meld raises `UnresolvedInputError`, as the owner's does,
where it raised `SpellbookValidationError` and pinned the spell broken for the owner.

## Checks
Both orders after a borrow and after a late bind, both load drivers, the SpellContract cases, warm melds timed.
