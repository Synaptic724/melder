<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Architecture patch: the check of a Book (#531)

- **From:** commit 01dc4a85d (Melder 0.2.8393). Not built.
- **Built from:** the plan in the comment of #531 of 2026-12-30, approved by the owner that day with two additions: a
  conjure and a late bind are serialized with the check. Covers #385, #386, #210, #541, #392, #502, #503, #522, #528
  and #544. The design patch of `531_what_a_check_looks_at` is a draft and doesn't have the transaction yet.

## Behavior (`src_architecture.md`: the meld-time validation gate, the transaction mediator, incidents)
- `validate_resolution()` runs as a mediator transaction on the Book and goes class by class, each held as a meld holds
  it, what a class is built on first. Conjure, the check and a late bind are serialized with each other.
- Each change marks what took anything it added or removed, walked up, and retires old verdicts. The check looks only
  at marked and broken classes.
- Each class is judged by itself, keeps its own verdict and reasons, and gets its own incident.

## Boundaries
The warm meld path doesn't change. Not in this wave: incidents that point to their cause's (#529) and the incidents of
a cleanup (#387). Open with the owner: whether `cleanup_spell` joins the transaction.
