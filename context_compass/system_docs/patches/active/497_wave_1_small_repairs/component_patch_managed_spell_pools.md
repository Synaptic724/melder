<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Managed Spell Pools

- **From:** commit 8ed98db21 (Melder 0.2.8354). Not built.
- **Built from:** the plan of wave 1 (#497), with both proposals. The owner signed it off on 2026-12-28.

Allowed by: the cleanup law, "It releases every reference that it holds" (D57, D64); D11 for objects that are out.

## State and cleanup (#491)
- before: "descriptive tombstones (spell id and name, binding, frame, owner conduit id, mode, limit, timeout, reset and
          disposal names, `managed_class`)"
- after:  `managed_class` is no tombstone. A cleaned pool holds no reference to the class it managed, and
          `managed_class` raises. The names, the numbers, the lock and the condition stay, for the error that a late
          release or build gets. The disposal names stay as the pool's own copy, because an object that is just being
          built on another thread is disposed with them.
- stays:  objects that are out are their holders'. A pool is unregistered before it is cleaned.

## Failure modes
- new: `managed_class` on a cleaned pool raises.

Validation: a test that the class can be collected after cleanup; the test that says the pool keeps its class changes.
No change: interface otherwise, locks. Open: none.
