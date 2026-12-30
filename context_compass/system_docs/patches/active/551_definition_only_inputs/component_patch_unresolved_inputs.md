<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: a constructor that needs a definition-only class (#551)

- **From:** commit 9da47874c (Melder 0.2.8382). Not built.
- **Built from:** part 2 of #551, approved by the owner on 2026-12-30: the named error for both ways of asking, which
  turns back the decision of 2026-09-19. One landing with #553 (a test only, no docs).

## Behavior (`src_components.md`: "Requirements Extraction (Phase 1)", "Meld Resolution Runtime", "Flow: Unresolved
Input"; `src_architecture.md`: unresolved inputs)
- An input that asks for a definition-only class, by annotation or `SpellMap`, and gets no value raises
  `UnresolvedInputError`: the parameter expects a definition-only class, supply it with `override=`. A constructor is
  never handed the `SpellMap` itself.
- Unchanged: a plain default is used; an `override=` value works; a `unique` built with one is returned again without
  it; a consumer whose whole child is supplied never builds that child, so nothing is asked.
- A warm meld costs nothing more: on the path where a check would cost time, it runs only after the constructor has
  failed, and a `TypeError` raised inside the constructor's own body still comes out as that `TypeError`.

## Interface and failure modes
Changed: the error was Python's `TypeError` and is now `UnresolvedInputError` (a `MeldExecutionError`, so a
`RuntimeError`); code that catches `TypeError` there misses it.
