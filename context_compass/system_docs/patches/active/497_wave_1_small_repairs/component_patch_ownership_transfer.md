<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Ownership Transfer

- **From:** commit 8ed98db21 (Melder 0.2.8354). Not built.
- **Built from:** the plan of wave 1 (#497), with both proposals. The owner signed it off on 2026-12-28.

Allowed by: entry Ownership Transfer, "After a failed transfer, everything is as it was. What couldn't be taken back
stands in the error and in an incident (D16)", and its "Cleanup": "the call that made the transfer does it before it
returns, also when it fails".

## Behavior: a failed transfer (#475)
- before: "its undo gives no borrower the spell back, and leaves the target's Book as the owner in the spell states, so
          its incident goes there and closes at once"
- after:  the undo gives things back in this order: the spell to its old owner, then the link from the side that had
          made it, then the share with its own permission and reason, then the cluster shares. The spell states name the
          old owner again, so the incident goes to the old owner's Book. A borrower melds the same object again.
- stays:  the call raises its own error; a step that fails is kept, named in the note, the log line and the incident.

## The incident's end (the Subcomponent's "Incidents' fields")
- before: "then the post-open check (`_settle_if_no_open_reason`) settles them when the lineage has no open reason left
          in that Book" and "resolves when its Book announces the lineage settled or gone"
- after:  after a complete undo, as before: it closes with the next check that passes (at once, when nothing is owed).
          When an undo step failed or a version stayed behind, `ownership_transfer_failed` closes only when the spell
          leaves its Book. An agent can still mark it as seen. The reminder
          `ownership_transfer_needs_revalidation` is as before.

## Cleanup (#490)
- before: "The helper of the real transfer and of its sub-transfers is never cleaned." and "The plan a call returns is
          the helper's own summary dict."
- after:  the call that makes a helper cleans it up before it returns, also when it fails, and so for the helpers of
          dependencies. The call returns a copy of the plan, because the helper empties its own.
- stays:  a failed transfer keeps its pending-change record.

## Validation
- new: a test for each of the three causes of #475 (links from both sides, a read-only share) and one for #490.
- the existing transfer tests whose stand-ins copy today's code change with the repair.

No change: interface, ordering of locks. Open: none.
