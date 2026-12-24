<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# src_components_design.md: one entry for each part

**Draft, 2026-12-24. The owner hasn't agreed to it yet.** A line with a D-number is one of the owner's decisions
(`decisions/INDEX.md`). *Proposed* is the architect's. *Recovered* means that the code does it today, and nobody has
said yet that it was meant.

## C3 Components Catalog

### Component: SpellCompiler

- **Job:** Works out what a spell needs, checks the graph, and prepares how an object is built. It never builds one,
  and it doesn't decide who may meld.
- **Promises:**
  - A constructor gets what its annotations ask for, as `constructor_parameters.md` says (*recovered*).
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
- **Used by, and uses:** Used by Spellbook, at conjure and at a late bind, by Meld for a check that is owed, and by
  DevOps Control Plane. Uses Binding Pipeline, for what was read at the bind, and DevOps Control Plane, where it
  records its result.
- **How we'll know:** `tests_components_design.md`, once it's written. Until then, the cases stand in
  `constructor_parameters.md`.
- **State:** Built. Known differences:
  - #390: an inherited constructor's names are looked up in the subclass. A class then can't be bound, or gets
    another object than it asked for.
  - #392: the check of a whole Book replaces every plan, also beside melds, and can freeze a spell.
  - It writes the finished plan into the creation context, which belongs to Meld.
- **Made with:** Plain. No pattern is fixed.
- **Details:** `constructor_parameters.md`
- **Why:** `decisions/INDEX.md`, D5, D8, D9, D13, D17, D18, D36 and D47. The facts stand on #398, in melder_0's
  answer A.
- **Still open,** all for the owner, and as today until then:
  - A class with both `__new__` and `__init__`: only `__new__` counts. Was that meant?
  - A shape that Melder doesn't read, such as `Sequence[Handler]` or two types in a union: nobody is told, and the
    meld fails with Python's own error. Should conjure say it?
  - With #390 repaired, a subclass can no longer redirect what its base asks for by giving that name to something
    else. That works today when the annotations are text. It has to stand in the release note.
