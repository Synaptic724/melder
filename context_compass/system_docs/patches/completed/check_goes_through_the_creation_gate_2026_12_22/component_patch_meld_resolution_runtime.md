# Component patch: Meld Resolution Runtime, the rebuild window - check_goes_through_the_creation_gate_2026_12_22

## Before (0.2.8346)
- `CreationContextRebuild` accepted several spells, but every caller handed it one: the spell a meld recompiles.
- Each gate drained with the gate's own 30 s, so several gates could add up. The error named no spell.
- A gate whose index ended while the window waited for its lock raised AttributeError with that lock still held.

## After (0.2.8347)
- A whole-Book check hands it every spell of the Book. The window reads every gate once, takes the gates' locks by
  index id, closes them all, then drains them. One deadline covers the locks and the drain: `timeout_seconds`, 30 by
  default, 1 for a check.
- A lock another window still holds at the deadline raises RuntimeError naming its spell. A drain that runs out raises
  RuntimeError naming the spells still being built, chained from the gate's own error. Either way every gate it took is
  open again and nothing was rebuilt.
- A spell that was disposed, or a gate that ended, while the window opened is skipped, and its lock is let go: the spell
  has left its Book. A disposal takes no transaction, so it can land there, also while the window waits at another gate.
- The window's exit is what it was: it publishes the contexts whose plan is present, or records the failure, then
  reopens the gates it found open and releases their locks in reverse.

## State and failure deltas
- The melds of the Book wait at its gates for the length of a check: about 34 ms for 100 spells, measured.
- A meld's own rebuild gets its 30 s for the lock and the drain together; it waited for the lock without a limit before.
  Its errors say more.

## Validation expectations
- Unit tests: one deadline over several gates and over a gate another window holds, the names in both errors, every gate
  open and every lock free after them, a spell that ended before the window opened and while it waited, a gate that
  ended. Of the existing window tests only the one on a failed drain changes: the gate's own error is now the cause of
  the one raised.
