<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Binding Pipeline, the code digest reads each thing once

- **From:** commit bebe94d84 (Melder 0.2.8372). Not built.
- **Built from:** the plan in part 2 of #409 (with #411, #554, #555), approved by the owner on 2026-12-30 with his two
  conditions.

Allowed by the signed design of Binding Pipeline (its checks 1 to 5) and D6. The owner's conditions: every id comes from
the real code and data of the very thing that is bound, never from one that only looks like it; and code that has been
read is reused by other classes.

## Purpose and boundary
`spell_code_digest.py` and a new module beside it. The same data gives the same id, in every process and whatever the
order it was built in; different data gives a different id.

## Behavior (`src_components.md`, Binding Pipeline: "Spell identity and the binding manifest" and its neighbours;
`src_architecture.md`, "The spell_id is the code; the binding is a manifest")
- Each thing is read once and gets a text of its own, which whatever leads to it uses; things are read one after the
  other, so there is no limit to the depth.
- A circle counts by what each object holds, how many there are and how they hang together, not by where the reading
  starts or the order of a set; look-alikes are told apart, and those that can swap places are taken together (#554).
- A whole text over a million characters counts each part over 1,000 by its SHA-256; a short text that looks like such a
  digest doesn't get the long one's id.
- `__slotnames__` doesn't count (#555).
- What is read for one id is let go of as soon as the id is there, also when the reading raises.
- "what the id work remembers - the code digests and the third-party verdicts - lives until the Book ends (#409)"
  after: a Book's memory of code is cleared at the end of the conjure and at the end of each later bind window, under
  the bind lock.
- Containers are still copied in one step before they are read.

## Interface and failure modes
Breaking: a few ids change once (data with a circle, deeper than about 250, or over a million characters; a class whose
objects were copied or pickled before its bind). A saved world loads, because the loader translates; saved build plans
are made anew once; a saved research history keeps the old ids.

## Same line elsewhere
The source graph: `SpellCodeDigest`, the new node, `Bind` and `Spellbook` for the clearing.

## Validation
Each row of the plan's table as a test; cases 1 to 5 of the design; ids of ordinary classes against today's; the same
data in two processes; look-alike wirings.

## Unknowns
1. Known limits: an object whose data changes after its bind, and two objects that look alike as `[a, a]` and `[a, b]`
   with equal lists, still get one id (#462); the order of a dict counts; a library object counts by its type.
2. The new module's name and the places that clear the memory are read from the code at the merge.
