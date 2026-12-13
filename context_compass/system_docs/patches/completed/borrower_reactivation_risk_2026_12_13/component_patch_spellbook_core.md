# component_patch: Spellbook Core (the borrower's contracted maps)

## Metadata
- Patch ID: borrower_reactivation_risk_2026_12_13
- Component: Spellbook Core (Binding and Conjure) - `Spellbook._reactivate_contracted_spell`,
  src/melder/aether/spellbook/spellbook.py
- Created: 2026-12-13T11:30:00Z

## Before
- `_reactivate_contracted_spell(conduit_id, spell)`: under the Book lock, takes the parked borrowed copy out of
  `_inactive_contracted_spells` and puts it back in the three active contracted maps and `_spell_id_pool`; after the
  lock, once conjured, marks the SpellContract consumers of the copy's key (`_mark_contract_dependents_dirty`, rule 2).
  It registers nothing with the RiskManager. Callers: `_activate_contract_spell` (the notch's
  `Conduit._activate_borrowed_spell`) and `_ensure_contracted_active` (the notch's `ConduitWard._emit_index_notch`).
- `_add_contracted_spell` (a first copy) ends with `_register_spell_with_risk_manager(self._conduit._id, spell)` when
  conjured; `_apply_notch` registers the lender's own promoted version the same way.

## After
- `_reactivate_contracted_spell` ends, after the consumer mark and still outside the Book lock, with
  `_register_spell_with_risk_manager(self._conduit._id, spell)` when the Book is conjured and has its conduit - the
  guard `_add_contracted_spell` uses. The registration is the existing best-effort helper: a RiskManager failure is
  logged and the reactivation stays published, as for a first copy.

## State and Failure Deltas
- The borrower Book's RiskManager bucket for its root conduit recomputes the copy's index from the conduit's verdict
  for the version now active; for a version the conduit never compiled that is `unknown`, so the Book flag goes up.
- No new failure: the helper logs a RiskManager error instead of raising.

## Dependency Ordering
- The registration runs after the Book lock is released and takes the RiskManager's lock alone, as from
  `_add_contracted_spell`; the RiskManager reads the registry's conduit state without its lock and calls the Book's
  flag setter outside every lock. No new lock-order edge.

## Validation Expectations
- Component, the GIL off: a lender stages version 2 after conjure; a borrower borrows the index (or is granted the
  parked version 2) and melds version 1; the lender notches to version 2; the borrower's meld of version 2 builds it
  by spell_id, class, name and index id, and again on a second meld. Each failed before the change with RuntimeError
  "Cannot build CreationContext before spell_codegen_creation exists. ...".
