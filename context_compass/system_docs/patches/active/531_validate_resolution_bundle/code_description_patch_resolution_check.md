<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Code description patch: order and holds of the check (#531)

- **From:** commit 01dc4a85d (Melder 0.2.8393). Not built.
- **Built from:** the plan in the comment of #531 of 2026-12-30, approved by the owner that day with two additions: a
  conjure and a late bind are serialized with the check. Covers #385, #386, #210, #541, #392, #502, #503, #522, #528
  and #544. The design patch of `531_what_a_check_looks_at` is a draft and doesn't have the transaction yet.

## Order
1. The transaction on the Book is admitted; conjure, another check and a late bind wait for it, or it for them.
2. The classes to look at are the marked and the broken ones, dependencies before what is built on them.
3. For each: hold the class as a meld does, check it alone, keep its verdict and reasons, open or resolve its incident,
   let it go. A class that a cleanup takes away meanwhile is passed over.
4. After the last one, one error names every class that failed, and why.

## What must hold
No path holds two classes' holds at once on behalf of the check. A change that lands during a run leaves its marks for
the next look; a verdict taken before a mark is retired by it.

## Checks
The 14 component tests of commit 9260413f2 (13 strict xfails become passes), warm melds timed, and races of checks
beside melds, binds and links.
