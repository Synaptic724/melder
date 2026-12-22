# Component patch: Conduit Runtime, the whole-Book check - check_goes_through_the_creation_gate_2026_12_22

## Before (0.2.8346)
- `validate_resolution()` ran phases 1-4 and 5-11 over the Book with no gate, beside any meld and any other check, in
  both frame modes. It could leave a spell's switch at 1 with nobody building, and every later meld of that spell
  waited; two checks at once broke each other; a check beside a meld's own rebuild stalled until the phase barrier.

## After (0.2.8347)
- Automatic: it returns `SpellSystemStates.get_conduit_resolution_state(conduit_id)`, the state conjure recorded.
- Dynamic: one `CreationContextRebuild` over `list(spellbook._spells.values())` with `Conduit._CHECK_TIMEOUT_SECONDS`
  (1.0) around both runs. Parked versions are not in it: no meld reaches them and no phase visits them.
- A structural run that finds broken spells still raises its SpellbookValidationError, and each spell's incident is
  still recorded, now after the gates are open again.

## State and failure deltas
- New failure: RuntimeError after one second when a meld of the Book does not leave its gate - a slow constructor, one
  that melds another spell itself, or one that runs the check itself - or when another check or a meld's own rebuild
  does not let a gate go. Nothing was checked; the call can be repeated.
- `spell_broken` incidents, verdicts and the returned state are what they were.

## Validation expectations
- Component tests, each failing on 0.2.8346: a check waits for a meld that is building, and later melds work; an
  automatic check returns conjure's state and rebuilds nothing; two checks at once; melds beside checks through the
  Book's own conduit and through a borrower's; a constructor that melds makes the check throw after about a second,
  names itself in the error and still finishes, and the next check passes; a check behind a rebuild that does not end,
  or from inside a constructor, throws; a spell cleaned up while the check waits is left out of it.
