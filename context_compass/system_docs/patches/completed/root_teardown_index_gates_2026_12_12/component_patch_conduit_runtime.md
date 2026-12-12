# component_patch: Conduit Runtime (Normal and Lesser)

## Metadata
- Patch ID: root_teardown_index_gates_2026_12_12
- Component: Conduit Runtime (Normal and Lesser) - conduit.py and its Key Files creation_gate.py and
  creation_gate_controller.py
- Created: 2026-12-12T12:28:22Z

## Before
- `Conduit._cleanup_normal_conduit` left its cluster and its Nexus record, then (step 1) unregistered its own conduit
  gate and cleaned it at once, with no drain, and went on to the meld runtime, the ward (lessers), the SpellSpaces, the
  stores, the frame and the Book. Nothing closed its lessers' gates or its Book's index gates before the ward and the
  Book were torn down, and nothing waited for a meld already inside any of them.
- A terminal close existed only inside `CreationGate.close_and_wait_until_free`, which waits right after it closes; the
  controller's lineage drain (`close_and_wait_until_conduit_lineage_free`) closes and waits gate by gate, each with its
  own deadline, and raises on a timeout.

## After
- Step 0.5 of `_cleanup_normal_conduit`, after the cluster leave and the Nexus record removal:
  `_close_gates_for_teardown()` reads its own Book's index ids (`Spellbook._own_spell_index_ids`, skipped when the
  Book is already cleaned) and calls `CreationGateController.close_for_teardown(self._id, index_ids,
  timeout=Conduit._TEARDOWN_DRAIN_SECONDS)`. Gates still held at the deadline are logged at WARNING with their ticket
  counts; an error is logged at ERROR; neither stops the teardown.
- `CreationGate.close_terminally()`: `_closed=True`, `enabled=False`, the event set, under the gate lock; tickets held
  stay counted; idempotent; raises RuntimeError after `cleanup()`. `close_and_wait_until_free` is unchanged.
- `CreationGateController.close_for_teardown(...)`: gathers the lineage's conduit gates and the registered gates of the
  index ids given (missing ids skipped), closes all of them terminally, then polls `has_active_tickets()` every
  `interval` seconds until none holds a ticket or `timeout` has passed; returns `{"conduit:<id>" |
  "spell_index:<id>": count}` for the gates still held, empty when drained. Unregisters and cleans nothing; never raises
  for a timeout.
- `Conduit._TEARDOWN_DRAIN_SECONDS: ClassVar[float] = 1.0`.

## State and Failure Deltas
- New failure seen by callers: a meld that arrives at a lesser of a root being torn down, or at one of its Book's
  indexes through a borrower, raises RuntimeError("CreationGate is closed.") from the gate door; before, it could enter
  and fail later on a half-torn-down conduit, or succeed against cleaned state.
- A meld inside at the deadline: the teardown logs a WARNING and goes on; the meld fails when it leaves (its ticket
  release or a later step meets cleaned state), as a meld racing a teardown always did.

## Dependency Ordering
- Conduit lock (held by `cleanup`) -> Book lock (`_own_spell_index_ids`), the order step 5 (`Spellbook.cleanup`)
  already takes -> gate lock (`close_terminally`). The wait holds the conduit lock only; no meld takes it (the meld
  package calls none of the conduit methods that take it). No new lock or lock-order edge.

## Validation Expectations
- Unit, GIL off: `close_terminally` refuses new admissions at once and keeps held tickets; it wakes a parked admission
  with the refusal. `close_for_teardown` closes the lineage and the named index gates only; waits for work already
  inside; at its deadline returns what is still inside; refuses after the controller's cleanup.
- Component, GIL off: a meld inside finishes before the teardown ends; a lesser's meld during the wait is refused; a
  meld held past the deadline leaves the teardown to go ahead after about one second and then raises.
