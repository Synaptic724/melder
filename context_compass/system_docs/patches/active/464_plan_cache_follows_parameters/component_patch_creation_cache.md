<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the release-bound creation cache: what the world stamp holds

- **From:** commit 9a56e9f27 (Melder 0.2.8359). Not built.
- **Built from:** the plan in part 2 of #464 and the sentence in its part 3, signed off by the owner on 2026-12-29.

Allowed by the sentence: "A plan from an earlier run is used only while the code and the binding of every spell in the
Book, the kind of world, and what each constructor parameter means are unchanged: what it asks for, what a `SpellMap`
or a `SpellContract` names, and the plain values that its `override` hands over. Otherwise all plans of the Book are
made anew."

## Purpose and boundary
Unchanged.

## Behavior (`src_components.md`, "Spellbook Core: release-bound creation cache")
- new, "Generation 28": the world stamp takes in one more line for each spell, with what its parameters mean: the
  class or Protocol that a parameter asks for, with its module, one or a list, and whether it may stay empty; the spell,
  frame and binding name that a `SpellMap` or `SpellContract` names; and for an `override` the names and each number,
  text, `True`, `False` or `None`. Any other value only counts as "read at each start".
- The structural key's own rule over what the parameters mean (`annotation_refs`) goes, because the world stamp covers
  it. The stamp, one for both halves, is the only rule. When it differs, the Book makes all its plans anew.
- The text of a spell is worked out once, kept with what was read at its bind, and ends with it.

## Interface and failure modes
No new call and no new error. One change a user sees: an `override` with a number or text that differs at every start
makes the plans anew at every start, where such a start silently got the first value.

## Same line elsewhere
The structural snapshot seam ("a changed world stamp or binding hash (0.2.8258)"), the flow that classifies the bundle,
and "the creation cache is generation 26" style lines, which speak of their own changes and stay.

## Validation
The plan's table; 43 unchanged programs of the plan's author.

## Unknowns
1. The plan leaves two mistakes unnoticed on a later start: a `SpellMap` that names another ready object under the old
   binding name, and two consumers that give one shared object equal lists and later two different ones. Are they to
   be written down as known limits? This patch does so.
