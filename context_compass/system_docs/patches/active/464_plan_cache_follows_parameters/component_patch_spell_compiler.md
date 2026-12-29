<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: SpellCompiler: what a saved plan holds

- **From:** commit 9a56e9f27 (Melder 0.2.8359). Not built.
- **Built from:** the plan in part 2 of #464 and the sentence in its part 3, signed off by the owner on 2026-12-29.

Allowed by the sentence: "A plan from an earlier run is used only while the code and the binding of every spell in the
Book, the kind of world, and what each constructor parameter means are unchanged: what it asks for, what a `SpellMap`
or a `SpellContract` names, and the plain values that its `override` hands over. Otherwise all plans of the Book are
made anew."

## Purpose and boundary
Unchanged.

## Behavior (`src_components.md`)
- "persisted phase-11 rows carry the reference for every non-scalar value and the scalar itself otherwise"
  after: a saved plan holds a reference to each value of an override.
- "`CodegenSignature.project_contract_payload_entry` writes a `None`/`bool`/`int`/`float`/`str` value (or an exact
  tuple of those - the freeze fixed points) as itself and any other value as its ref; (...) so persisted rows never
  carry a non-scalar payload value"
  after: it gives the ref for each value, the positional ones element by element; no row carries a payload value.
- The structural payload's key (`{format, spell_id, binding_hash, annotation_refs}`): follows the code, see the other
  component patch.

## Interface and failure modes
Unchanged: a ref whose consumer, parameter or key is missing raises at hydration.

## State, lifecycle, ordering
Hydration already resolves refs to live values; it now does so for plain values too.

## Validation
Values arrive after a restart as they did, a list or an object of one's own too.

## Unknowns
1. Are the refs only in saved rows, or also in the rows of a plan built in this run? To be read from the code.
