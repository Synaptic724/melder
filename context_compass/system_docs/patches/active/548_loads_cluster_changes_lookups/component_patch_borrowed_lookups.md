<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: a lookup by spell_id answers that version (#558)

- **From:** commit efd012b84 (Melder 0.2.8377). Not built.
- **Built from:** the plans in part 2 of #548, #549 and #558, one landing, approved by the owner on 2026-12-30 with each
  sentence or rule and the recommended choice.

## Behavior (`src_components.md`: "Spellbook Core" lookups, "ConduitWard and Contracts", "ConduitWard Contract Graph")
- The borrowed side of a lookup by spell_id and the borrowed lists answer exactly that version, active or inactive, from
  the borrower's Spellbook, never another; the walk over the SpellIndex goes. Meld still refuses an inactive one.
- "`_get_spell_in_contracts`, `_get_all_spells_in_contracts` and `_validate_contracts_and_define` still resolve a
  granted row by its index (the owner's to decide)" and "`get_spells_in_contract_by_conduit` leaves a parked loan out":
  go.

## Interface and failure modes
Changed answers: the old id answers with the old version; a version never borrowed answers None; the lists give each
borrowed version once, inactive ones too, and `validate_contracts_and_define` accepts a link with an inactive loan.
