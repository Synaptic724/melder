# architecture_patch

## Metadata
- Patch ID: root_teardown_index_gates_2026_12_12
- Status: implemented at 0.2.8331; merged into src_architecture, src_components, tests_components and the source
  graph. Written after the code: the patch gate wants it before, and the miss is recorded on epic #209.
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-12T12:28:22Z
- Updated: 2026-12-12T12:41:44Z

## Patch Scope and Non-Goals
- One change, one notch (0.2.8331), C10 of epic #209; the owner's decisions of 2026-12-12:
  - a root's teardown ends the creation gates of its Book's indexes (C10): the Book's teardown unregisters and cleans
    each index's gate, as a single lineage end (`_destroy_spell_index`) already does;
  - before it tears anything down, the root's teardown closes every gate it owns terminally - its own, its lessers'
    and its Book's indexes' - so a meld that arrives afterwards is refused at once with RuntimeError("CreationGate is
    closed."), and it waits for the melds already inside under one deadline of at most one second (the owner's limit);
  - a meld still inside at the deadline is logged at WARNING and the teardown goes on; that meld fails when it leaves.
- Non-goals: the notch's and remove_from_index's temporary freeze (`close_and_drain`, which parks newcomers) is
  unchanged; a lesser's own permanent teardown (`_cleanup_lesser_conduit`) is unchanged; the Aether and frame teardown
  order is unchanged; `cleanup_spell` stays outside the mediator (#273); no new public API on Conduit or Spellbook.

## Changed-Components Matrix
| component | change_type | rationale | depends_on |
|---|---|---|---|
| Conduit Runtime (Normal and Lesser) | modify | the root's teardown closes its gates and drains them first; the gate and controller primitives it uses | Spellbook Core |
| Spellbook Core (Binding and Conjure) | modify | the Book's teardown releases each index's gate; the index ids its own versions hold | Conduit Runtime |

## Interface and Boundary Deltas
- Conduit and Spellbook public API: no signature change. Behaviour of `Conduit.cleanup()` on a root: a meld that
  arrives through one of its lessers, or through another Book that borrows one of its indexes, after the close is
  refused with RuntimeError("CreationGate is closed."); the teardown waits up to one second for the melds already
  inside; afterwards no gate of its Book's indexes stays registered with the frame's CreationGateController.
- New methods on the synchronization primitives (documented, internal to Melder's runtime):
  `CreationGate.close_terminally()`; `CreationGateController.close_for_teardown(root_conduit_id, spell_index_ids,
  timeout=1.0, interval=0.005) -> Dict[str, int]`.
- New internals: `Conduit._TEARDOWN_DRAIN_SECONDS` (ClassVar, 1.0), `Conduit._close_gates_for_teardown()`,
  `Spellbook._own_spell_index_ids()`, `Spellbook._release_index_gate_for_teardown()`. `Spellbook._release_unwound_gate`
  gains its second caller.

## Cross-Component Invariants
- A root's teardown leaves no gate registered under its Book's indexes - its active members' and those only parked
  versions hold - and cleans each one.
- A root's teardown never closes or releases another Book's gate: the borrower's contracted copies are not in its
  Book's `_spells` or `_inactive_spells`, so a borrower's teardown leaves the lender's index gate registered and open.
- From the close (teardown step 0.5) to the end of the teardown, a meld that reaches one of these gates is refused at
  once; none parks.
- The teardown waits at most one second in total, however many gates it closed.

## Migration and Rollout Order
1. Failing-first unit tests (`close_terminally`, `close_for_teardown`) and component tests (index gates released,
   a parked-only index's gate released, a lender's gate left, a meld inside finishes, an arriving meld refused, the
   deadline) with the GIL off. Done: 11 failed before the change.
2. The change in creation_gate.py, creation_gate_controller.py, conduit.py and spellbook.py. Done: 115 passed.
3. This patch and its consumption mapping on #209.
4. The C10 probe re-run and the full suite once, the GIL off.
5. src_architecture and src_components (Sequence: Cleanup, the invariants, the failure modes, the C1 code map, the
   numeric citations into the four files), the release note and the notch; assets and bundles rebuilt last.

## Rollback Constraints
- Nothing persisted, cached or recorded changes shape. Reverting the commit restores the old teardown.

## Risks and Unknowns
- A teardown started from inside a meld of the same root waits the whole second on that meld's own ticket (a gate
  counts tickets, not threads), then goes on.
- A `cleanup_spell` racing the root's teardown can clean a gathered gate during the wait; the poll then raises,
  `_close_gates_for_teardown` logs ERROR and the teardown goes on without waiting for the rest. Coordinating the two
  is the agents' part (the owner's ruling on #273).
- UNKNOWN: none open on these code paths.

## Ticket Coverage Matrix
| requirement (C10; the owner's decisions of 2026-12-12) | patch section | validation |
|---|---|---|
| the root's teardown ends its indexes' gates | Spellbook Core patch | component: index gates released; parked-only index's gate released; probe re-run |
| a lender's gates are left alone | Cross-Component Invariants | component: lender's gate registered, open, its meld works |
| every gate closed first; arriving melds refused | Conduit Runtime patch; code description | unit: close_terminally refuses and wakes parked admissions; component: an arriving meld is refused |
| the melds inside get at most one second | code description | unit: waits, and the deadline report; component: a meld inside finishes; the deadline, the late meld raises |
