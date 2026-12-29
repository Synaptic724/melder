<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: ConduitWard and Contracts

- **From:** commit 7ac866b23 (Melder 0.2.8355). Not built.
- **Built from:** the plan of wave 2 (#497), all five points, approved by the owner on 2026-12-29.

## Behavior (#415)
- before: "Ordered two-ward locking covers creation and `_sever_link`, and not the end of a root: there
  `_sever_all_linked_conduits` ends each link with its own ward's lock held and without the peer ward's (...)"
- after:  the end of a root ends each link under the locks of both wards, in the order of `sever_link`, before it takes
  its own lock. A link that arrives in between sends it round once more.
- stays:  "Order: sever the links, end the children, leave the parent's registry, (...)".

## Failure modes
- goes: `cleanup_spell` or a bind of a borrower failing beside a linked root that ends.

No change: interface, ownership of contracts. Validation: several linked roots ending at once; nothing hangs.
Unknowns: none.
