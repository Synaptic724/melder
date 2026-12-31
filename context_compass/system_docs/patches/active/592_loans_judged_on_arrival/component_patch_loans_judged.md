<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: the mediator, the ward, the Book and the check (#592)

- **From:** commit 3f62f18cb (Melder 0.2.8397). Not built.
- **Built from:** the plan in the comments of #592 and the design melder_0 gave with it, approved by the owner on
  2026-12-30.

## Behavior (`src_components.md`: the transaction mediator parts, "ConduitWard and Contracts", "Spellbook Core",
"Meld Resolution Runtime")
- `TransactionSession` keeps callbacks, one per key; `TransactionMediator` runs them after a root session has committed
  and released its claims.
- When a borrowed copy is added or made active again, the borrower's Book registers one; on a lender's late bind, which
  has no session, the ward calls it after lending.
- It judges the Book's borrowed classes that owe a check, for its root conduit, class by class, as a loan's first meld
  judges it (against its lender's Book), with incidents in a dynamic frame. It raises nothing. Only compiled classes are
  judged: one that waits to recompile (during a load, or after a notch with `validate=False`) is left to its meld.
- A loan is judged on arrival only when the borrower also holds everything it is built on; otherwise its first meld
  judges it and a check of the borrower reports it, as before. So no behaviour changes.

## Interface and failure modes
No new public call. A refused loan shows at its meld and in the incidents, not as an error of the borrow.
- A loan's incident reads as a meld's.
