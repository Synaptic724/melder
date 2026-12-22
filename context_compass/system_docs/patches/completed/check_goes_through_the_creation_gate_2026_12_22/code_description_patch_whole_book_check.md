# Code description patch: the whole-Book check behind the gates - check_goes_through_the_creation_gate_2026_12_22

## Control flow, `Conduit.validate_resolution(refresh_structural=True)`
1. Refuse a cleaned conduit. Under the conduit's lock, resolve the conduit id (a lesser's root), the Book and its
   SpellSystemStates; release the lock.
2. Automatic frame: return the recorded state. Stop.
3. Open the window over the Book's active spells, with one second for all it waits for.
4. Inside: phases 1-4 unless `refresh_structural` is False, then phases 5-11 for the conduit.
5. Leave the window: publish, reopen.
6. A SpellbookValidationError (only phases 1-4 raise it) is recorded as incidents and raised again, gates open.
7. Return the recorded state.

## Control flow, `CreationContextRebuild.__enter__`
1. Set the deadline. Read each spell's index id, its gate and the gate's lock, once. A spell with no gate stays and
   holds nothing; one whose fields a disposal has deleted has left its Book and is left out.
2. In index-id order: take the gate's lock, until the deadline. If the gate ended while this waited, let the lock go and
   leave the spell out. Otherwise record the gate and whether it was open.
3. Close every gate, so a meld that arrives waits.
4. Drain every gate against the same deadline, polling each millisecond.
5. Clear the recorded build failure of every spell.
6. Any error on the way reopens what was closed, releases every lock and goes on. Step 2's timeout is a RuntimeError
   that names the spell whose gate is held; step 4's becomes one that names the spells whose gates still hold a ticket.

## Edge and error semantics
- The holder of a gate's lock is another check or a meld's rebuild, which can itself wait 30 s for a slow meld. No gate
  is closed while this waits for it, so melds go on.
- With no meld inside and no other window, a check never waits.
- A thread that is itself inside a gate (a constructor) waits for its own ticket and throws after the second.
- A Book with no spells, or none with a gate, opens an empty window.

## Idempotency and concurrency
- Two windows over overlapping sets take the shared gates in the same order, so they cannot lock each other out.
- The phase workers need spell locks and SpellSystemStates' lock. No thread holds a spell's lock while it waits at one
  of these gates without also holding a ticket the drain waits for, except a build inside another Book's plan (#209 note
  7969835395).

## Non-goals
- No retry when the drain runs out. No ticket for the check at its conduit's gate.
