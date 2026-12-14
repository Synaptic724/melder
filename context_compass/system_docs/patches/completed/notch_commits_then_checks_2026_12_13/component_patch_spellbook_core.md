# component_patch: Spellbook Core (the notch entry)

## Metadata
- Patch ID: notch_commits_then_checks_2026_12_13
- Component: Spellbook Core (Binding and Conjure) - `Spellbook._notch_spell` and its helpers,
  src/melder/aether/spellbook/spellbook.py
- Created: 2026-12-13T16:00:00Z; revised 2026-12-14 twice: the owner's choice of design and his `validate`
  parameter (architecture patch, Metadata)

## Before
- `_notch_spell` ran the seam, then `_check_notched_version` (Phases 1-4 for a version never compiled) and the
  borrower fan-out in one guarded section; a failed check or fan-out ran `_revert_refused_notch` and raised - the
  check's verdict as SpellbookValidationError with `_notch_refusal_line` ("... so the notch did not happen; ...").
  It returned the Spell.

## After
- The same seam and the same guarded section, in the same order: the check, then the fan-out. A check that raises
  SpellbookValidationError (the version is broken) is caught inside the section: its report is rebuilt at once with
  `_notch_broken_line` as its first line, chained from the check's error, and the section goes on - the fan-out
  runs, the promotion is journaled - and `_notch_spell` returns that error. Any other error in the section (the
  fan-out, or the check failing to run) reverts and re-raises, as before.
- Returns `Optional[SpellbookValidationError]`: None when the version passed its check or was not checked; a no-op
  notch returns None.
- `_notch_spell(..., validate: bool = True)`: with False the check is not run at all; the fan-out and the journal run
  as for a pass.
- `_check_notched_version(spell)` runs Phases 1-4 every time it is called (for a conjured Book): it no longer skips a
  version with a Phase-4 result or a Phase-5 root blueprint, so a remembered result - out of date when a cause was
  removed or a provider bound between two notches - is never trusted. A re-run recomputes the phases, as the meld
  gate's structural re-run does; Phase 5 and later artifacts are kept.
- `_notch_broken_line(broken, restored)` replaces `_notch_refusal_line`: the notch happened, the version stays active
  and broken, and the version to notch back to (or that the index had none).
- Docstrings: `_check_notched_version`, `_revert_refused_notch` (now an aborted window only) and `_apply_notch` (its
  notes on the entry's reversal, and on the borrower fan-out, which runs inside the window since design 2).

## State and Failure Deltas
- No new field. A broken incoming version stays active, registered, claimed and published; its Phase-4 result marks
  it broken and its lineage invalid; its gated per-conduit verdicts make every meld of it run the gate.

## Dependency Ordering
- Unchanged: the check runs inside the window with no Book lock held, as since 0.2.8262.

## Validation Expectations
- Integration: the notch stands for a broken version (index, lender, borrowers, Nexus, research); its message; a
  notch back and a sound notch afterwards. Component: a meld on another thread during the check waits for the window.
