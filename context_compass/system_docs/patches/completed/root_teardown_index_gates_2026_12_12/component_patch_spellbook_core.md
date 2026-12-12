# component_patch: Spellbook Core (Binding and Conjure)

## Metadata
- Patch ID: root_teardown_index_gates_2026_12_12
- Component: Spellbook Core (Binding and Conjure)
- Created: 2026-12-12T12:28:22Z

## Before
- `Spellbook._cleanup_spells` (the Book's teardown, under the Book lock) unregistered each active index from
  SpellSystemStates and cleaned its spell and the index, then retired the parked versions and cleaned the indexes only
  they hold (book_teardown_parked, 0.2.8260). It released no creation gate: `_release_unwound_gate` had one caller,
  `_destroy_spell_index`, so the gates of a torn-down root's indexes stayed registered with the frame's controller
  until the frame ended - measured on 0.2.8330: 3, 6, 9, 12 and 15 gates after five roots of three spells each.

## After
- `_cleanup_spells` reads the frame's controller through the Book's root conduit (`self._conduit`, None for an
  unconjured Book, which registered no gate) and, for every index it ends - each active member's after its
  SpellSystemStates unregistration, and each parked-only index before its cleanup - calls
  `_release_index_gate_for_teardown(controller, index_id)`, which runs `_release_unwound_gate` (unregister, then clean;
  a no-op when no gate is registered) and logs a failure at ERROR instead of raising.
- `_own_spell_index_ids()`: under the Book lock, the ids of the indexes of `_spells` and of every parked version in
  `_inactive_spells`, each once; contracted copies are not included. Raises RuntimeError when the Book is cleaned. The
  root's teardown passes them to `close_for_teardown`.
- Docstrings: `_cleanup_spells`, `_release_unwound_gate` (two callers now) and the two new methods.

## State and Failure Deltas
- After a root's teardown the frame's controller holds no gate under its Book's indexes, and each of those gates is
  cleaned. A straggler meld that still held one of them when it was cleaned fails when it leaves.

## Dependency Ordering
- Under the Book lock: the controller's registry takes no lock and the gate only its own; neither takes a Book lock.
  No new lock-order edge.

## Validation Expectations
- Component, GIL off: after a root's teardown, `get_spell_index_gate` is None for each of its indexes and each gate is
  cleaned; the same for an index minted by `remove_from_spell_index` and held only by the parked version; a borrower's
  teardown leaves the lender's gate registered and open. The C10 probe, re-run, shows no growth across roots.
