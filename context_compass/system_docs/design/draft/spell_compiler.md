<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Draft: SpellCompiler

This part isn't in the design yet, because the owner hasn't signed it off. After the yes, the entry moves into
`../src_components_design.md`, and the cases into `../tests_components_design.md`.

## Entry

- **Signed off:** Not yet. This is a draft.
- **Job:** Works out what a spell needs, checks the graph, and prepares how an object is built. It never builds one,
  and it doesn't decide who may meld.
- **Promises:**
  - A constructor gets what its annotations ask for, as `../constructor_parameters.md` says (*recovered*).
  - A class annotation gets the class that it names, or another version of the same index. When only a different
    class of that name is bound, the meld raises, and says so (D53). *Not built yet:* #408.
  - An annotation means what it means where the constructor is written: in its class, and in that class's module.
    That holds for an inherited constructor and for `__new__`, too (*proposed*). *Not built yet:* #390.
  - What is unclear is refused, and the report names every candidate and the way out (D8, D9).
  - What is missing waits as an input, and the meld names it (D9).
- **What people see:** At conjure, a report that names the spell, the parameter and what to write, and there is no
  conduit (D5). At a late bind, the same report. The spell stays bound, and can be melded once the cause is gone
  (D13). When a name in an annotation can't be found, the report says which one (*proposed*, not built yet).
- **Always holds:**
  - What a constructor asks for is read once, at the bind, and stays (*recovered*).
  - The check of the whole system and the check of one spell can each run without the other (D36).
  - Replacing the plan of a spell holds that spell, and no other (D17, D18).
  - A plan that an older Melder cached is never used (D47).
  - A plan from an earlier run is only used when everything that it was made from is still the same: the code and
    the binding of all spells in the Book, and the class that each parameter of a constructor means (*proposed*).
    *Not kept today* for the last one (#464). In doubt, plans are made anew (the owner, 2026-12-25).
- **Used by, and uses:** Used by Spellbook, at conjure and at a late bind, by Meld for a check that is owed, and by
  DevOps Control Plane. Uses Binding Pipeline, for what was read at the bind, and DevOps Control Plane, where it
  records its result.
- **How we'll know:** "Cases", below, once it's written. Until then, the cases stand in
  `../constructor_parameters.md`.
- **State:** Built. Known differences:
  - #390: an inherited constructor's names are looked up in the subclass. A class then can't be bound, or gets
    another object than it asked for.
  - #408: a class annotation is matched by the class's name alone. Another class of that name can arrive, and
    nothing raises.
  - #392: the check of a whole Book replaces every plan, also beside melds, and can freeze a spell.
  - It writes the finished plan into the creation context, which belongs to Meld.
- **Made with:** Plain. No pattern is fixed.
- **Details:** `../constructor_parameters.md`
- **Why:** `../decisions/INDEX.md`, D5, D8, D9, D13, D17, D18, D36, D47 and D53. The facts stand on #398, in
  melder_0's answer A.
- **Still open:** 3 questions, at the end of `../src_components_design.md`, under "Open questions: SpellCompiler".

## Cases

The seven cases for #390 and the ten for #408 (D53) stand in `../constructor_parameters.md`.
