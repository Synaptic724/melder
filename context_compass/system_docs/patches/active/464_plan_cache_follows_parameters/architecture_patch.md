<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the whole

- **From:** commit 9a56e9f27 (Melder 0.2.8359). Not built.
- **Built from:** the plan in part 2 of #464 and the sentence in its part 3, signed off by the owner on 2026-12-29.

Allowed by the sentence: "A plan from an earlier run is used only while the code and the binding of every spell in the
Book, the kind of world, and what each constructor parameter means are unchanged: what it asks for, what a `SpellMap`
or a `SpellContract` names, and the plain values that its `override` hands over. Otherwise all plans of the Book are
made anew."

## Scope and non-goals
- Scope: when a saved plan is used again, and what a saved plan holds.
- Not: the spell_id, which stays the code; anything on the way of a meld; remaking only the plans that changed.

## Changed components
`component_patch_creation_cache.md` (Spellbook Core) and `component_patch_spell_compiler.md`.

## Before and after (`src_architecture.md`)
- Sequence: Conjure Conduit, "every owned spell's captured rows carry the live key, the live world stamp"
  after: the same, and the world stamp now covers what every parameter means, for both halves of the cache.
- "A matching-rule change moves neither a structural payload's key nor the world stamp, so it bumps the
  creation-cache generation": stays; check the wording of the key against the code.
- new: a saved plan holds a reference to each value of an override.

## Invariants
- MUST: an unchanged program goes on using its saved plans, both halves.
- MUST: in doubt, the plans are made anew.
- MUST: a meld notices nothing.

## Migration, rollback, validation
The cache format goes to 28, so every saved bundle is cold once. One commit. Each row of the plan's table in both
kinds of world, the same programs unchanged, and the three cases over a link. Not run here.

## Tickets
#464.

## Unknowns
In the component patches.
