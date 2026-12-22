# Architecture patch: check_goes_through_the_creation_gate_2026_12_22

Ticket: https://github.com/Synaptic724/melder/issues/392 (check_freezes_melds), a story of #209. The owner's decisions
of 2026-12-22 (notes 7968787459, 7969453134 and 7969552054): the check freezes and drains through the CreationGate,
waits one second and throws; an automatic frame needs no gate and no check; the CounterSwitch and the meld path stay as
they are. One landing at 0.2.8347.

## Objective
1. `Conduit.validate_resolution()` rebuilds every spell of its Book, and until now it did so while melds used them. In a
   dynamic frame it runs inside the rebuild window a meld's own recompile uses, held over all of the Book's own spells:
   their index gates close, the melds inside finish, the phases run, the new contexts are published, the gates reopen.
2. The check waits at the gates for one second in all: for another check or a meld's own rebuild that holds one, then
   for the melds inside. Then it throws: nothing was checked or changed, and the gates are open again.
3. In an automatic frame nothing can change after conjure, and conjure ran every check. There the call returns the state
   conjure recorded and rebuilds nothing.

## Non-goals
- The meld doors, `CreationContextFactory`, `Spell._cleanup_creation_context` and the CounterSwitch: not one line.
- The 30 s a meld's own rebuild and a notch wait. The notch's stall beside a constructor that melds is #209 note
  7969139072.
- A check beside a notch (#209 note 7969834877), a spell bound while a check runs and a borrower's plan building the
  owner's `unique` spell (#209 note 7969835395). Each behaves as it did.
- A check beside a `cleanup_spell`, which takes the spell off the Book before it reaches the gate (#209 note
  7970506388). Fewer of those checks fail, and slightly more melds are refused after one.
- Which verdicts a check records. One broken spell still marks the whole Book (#209 note 7969139643).

## Changed components
- Meld Resolution Runtime: `CreationContextRebuild`.
- Conduit Runtime (Normal and Lesser): `Conduit.validate_resolution`.

## Invariants
- No meld of a Book's spell is inside while a check of that Book replaces its plan or context: neither a meld through
  the Book's own conduits nor one through a Book that borrows the spell, since the gate belongs to the spell's index.
- Two checks, or a check and a meld's own rebuild, meet at the first gate they share, before either takes the Book's run
  lock or a spell's lock. The order is index gates by index id, then the run lock, then spell locks.
- The runs inside take none of the Book, conduit, ward or frame locks, so a thread that holds one of those and waits at
  a gate (a root's teardown) cannot lock up with a check. A disposal waits at its gate holding none.
- However the check ends, every gate it closed is open again and every gate lock it took is released.
- A warm meld runs what it ran before.

## Interface deltas
- Public: `validate_resolution()` keeps its signature. New: RuntimeError after one second at the gates, naming the
  spells still being built, or the spell whose gate another check or rebuild holds. In an automatic frame it runs
  nothing, so it raises no SpellbookValidationError there; `refresh_structural` has no effect there.
- Internal: `CreationContextRebuild` takes a keyword-only `timeout_seconds`, 30 by default, one deadline for all it
  waits for at its gates. Its errors name the spells it waited for.

## Migration order
1. Tests first: the reproducer in both frame modes, two checks at once, checks beside melds of both Books, the throw.
   Each fails on 0.2.8346.
2. The source: the window, then the check. Then the three unit tests that pin an automatic check's phases.
3. The system documents, the source graph, the notch, the release note, the asset and bundle rebuild, the full suite and
   the warm melds timed against 0.2.8346.

## Rollback
Revert the landing's commit: the check runs beside melds again, and the freeze returns with it.

## Coverage (patch section -> implementation -> validation)
| Patch section | Implementation | Validation |
| --- | --- | --- |
| Objective 1 | conduit.py: `validate_resolution`; creation_context_rebuild.py | component tests written to fail first: the reproducer, two checks at once, checks beside melds of one and of two Books; both probes re-run |
| Objective 2 | creation_context_rebuild.py: `__enter__`, `_hold_gates`, `_drain_readers`; conduit.py: `_CHECK_TIMEOUT_SECONDS` | component tests of a constructor that melds, of one that checks and of a rebuild that does not end; unit tests of the deadline, the messages and the release |
| Objective 3 | conduit.py: `validate_resolution` | a component test in an automatic frame; the three unit tests, rewritten |
