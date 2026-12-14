# component_patch: Conduit Runtime (`Conduit.notch_spell`)

## Metadata
- Patch ID: notch_commits_then_checks_2026_12_13
- Component: Conduit Runtime (Normal and Lesser) - `Conduit.notch_spell`, src/melder/aether/conduit/conduit.py
- Created: 2026-12-13T16:00:00Z; revised 2026-12-14 twice: the owner's choice of design and his `validate`
  parameter (architecture patch, Metadata)

## Before
- The window: target check, `Spellbook._notch_spell` (seam, check, fan-out); a raise undid the fan-out and ended the
  transaction failed; success ended it committed and returned the Spellbook's result.

## After
- The same window. `_notch_spell` returns the check's error or None; the transaction ends committed either way, and
  the error, when there is one, is raised after `end_transaction(success=True)`. The call returns the Spell it
  resolved.
- `notch_spell(..., validate: bool = True)`, keyword-only: passed to `_notch_spell`; a non-bool raises TypeError
  before anything starts (the conduit checks its other arguments the same way).
- The docstring's contract, Args and Raises say a broken version stays active and broken and how to go back, what
  `validate` does, and correct the note that the borrowers move "after the window" (inside it since design 2,
  0.2.8275).

## State and Failure Deltas
- SpellbookValidationError now comes after the commit, with the notch standing. A failed fan-out or a check that
  fails to run propagates as before, the notch undone.

## Dependency Ordering
- Unchanged: the check and the fan-out run before `end_transaction`.

## Validation Expectations
- Unit: the check's error is raised after `end_transaction(success=True)`, and the fan-out ran; `validate` reaches
  `_notch_spell`; a non-bool `validate` is refused with nothing started. The borrower fan-out tests (design 2) pass
  unchanged.
