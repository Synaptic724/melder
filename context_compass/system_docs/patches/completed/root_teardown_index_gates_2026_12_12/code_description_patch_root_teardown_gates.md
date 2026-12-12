# code_description_patch: a root's teardown closes its gates, drains them under one deadline, ends its index gates

## Metadata
- Patch ID: root_teardown_index_gates_2026_12_12
- Component: Conduit Runtime (Normal and Lesser), with Spellbook Core
- Created: 2026-12-12T12:28:22Z

## Trigger Justification
- Concurrency and ordering: the close must reach every gate before the wait starts, the wait must be bounded, and the
  release must follow the drain.

## Control Flow
```text
Conduit.cleanup()                                        # holds the conduit lock
  _permanent_cleanup() -> _cleanup_normal_conduit()
    _leave_cluster_for_teardown(); _remove_conduit_record_from_nexus()
    _close_gates_for_teardown():                         # step 0.5
      index_ids = Book._own_spell_index_ids()            # Book lock; skipped when the Book is cleaned
      held = controller.close_for_teardown(id, index_ids, timeout=1.0):
        gates = lineage conduit gates + registered gates of index_ids
        for gate in gates: gate.close_terminally()       # all closed before any wait
        until no gate has tickets or the deadline passes: sleep(interval)
        return {label: count} for the gates still held
      held -> WARNING; an exception -> ERROR; the teardown goes on either way
    step 1: unregister and clean its own conduit gate (unchanged)
    steps 2-4.5: ward (lessers), SpellSpaces, stores, frame (unchanged)
    step 5: Book.cleanup() -> _cleanup_spells():          # Book lock
      for each active index: unregister its state; release its gate; clean spell and index
      for each parked version: retire it; then for each parked-only index: release its gate; clean the index
```

## Edge and Error Semantics
- No meld inside: the first poll finds no ticket and the teardown does not wait.
- A meld arriving after the close, at a lesser or through a borrower: `admit_ticket` raises RuntimeError("CreationGate
  is closed."); a caller parked on a gate at the close wakes with the same refusal.
- A meld inside at the deadline: reported, logged at WARNING; it fails when it leaves.
- A teardown started from inside a meld of the same root: its own ticket keeps the gate held, so it waits the whole
  second, then goes on.
- A Book already cleaned by an out-of-order teardown: no index ids; only the conduit gates are closed.
- A gathered gate cleaned meanwhile (a racing `cleanup_spell`): the poll raises; ERROR; the teardown goes on.

## Idempotency
- `close_terminally` on a closed gate changes nothing. `_release_unwound_gate` finds no gate the second time. The
  teardown itself runs once (`Conduit.cleanup` returns when `_cleaned`).

## Explicit Non-Goals
- No change to the notch's temporary freeze (`close_and_drain`), which parks newcomers by design.
- No raise from the teardown for melds that outstay the deadline; no retry.
- No change to a lesser's own permanent teardown.
