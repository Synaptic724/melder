<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Component patch: SpellCompiler, meld gate, Spellbook and incidents (#531)

- **From:** commit 01dc4a85d (Melder 0.2.8393). Not built.
- **Built from:** the plan in the comment of #531 of 2026-12-30, approved by the owner that day with two additions: a
  conjure and a late bind are serialized with the check. Covers #385, #386, #210, #541, #392, #502, #503, #522, #528
  and #544. The design patch of `531_what_a_check_looks_at` is a draft and doesn't have the transaction yet.

## Behavior (`src_components.md`: "SpellCompiler and Validation Pipeline", "Meld Resolution Runtime", "Spellbook Core",
the transaction admission parts, the incident parts)
- The check: one class at a time under that class's own hold; a late bind's compile holds its class the same way, so no
  meld is left waiting and no bind fails because of a check.
- Marks: one place works out, from what arrived and what left, every class that can be broken or freed, and marks it
  and what is built on it. A call that changes something doesn't pick its own marks.
- A refused class keeps the reasons with its verdict and raises them at every meld until it's checked again; a class
  that passes is no longer refused and its incident is resolved.

## Interface and failure modes
Changed: `validate_resolution()` no longer rechecks classes that nothing marked; it raises for faults that it only wrote
down before; and after a second provider or a cut link, a class that works today is refused, as in a fresh world.

## Two code facts (melder_0's reading, 2026-12-30)
- The late bind's compile runs after the bind window has released its claims (`Spellbook.end_transaction`, then
  `_finish_bind_window`), so serializing it means running it in a check transaction of its own.
- `ChangeControlManager._default_dirty_marker` is today's commit-time marking; `cleanup_spell` never reaches it,
  because it takes no transaction.
