<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: an open contract is a missing input, and a broken check marks what stands on it

- **From:** commit 5f0ebb2f8 (Melder 0.2.8365). Not built.
- **Built from:** the plan on #532 in its new form (#532, #535, #536), approved by the owner on 2026-12-29.

## Purpose and boundary
Unchanged. The meld path isn't touched (D18); a plan without an open contract is the same as today.

## Behavior (`src_components.md`)
- "Meld-Time Validation Gate" 8 and "Provider change: contract consumers and dependents follow": a consumer whose
  provider is gone no longer stays gated, and the gate no longer refuses it. It compiles, and its plan raises
  UnresolvedInputError, naming the class, the parameter, the contract and both ways out, when a meld needs the value and
  nobody supplies it (#532).
- "Unresolved inputs", with its diagrams and flows: an open SpellContract counts as one, a SPELL_CONTRACT socket without
  a dependency in the plan. An `override` that fills it is allowed everywhere, also on the class itself. What a parent
  hands down with a SpellMap or SpellContract override counts as supplied (#536).
- "Contract consumers marked on a provider change": a Book that contracts or loses a provider also marks the consumers
  in the Books that it borrows from.
- "System Validation" and `validate_resolution`: a whole structural run that finds a broken spell marks what is built on
  it, with a notch's walk, before it raises, so the broken spell's incident names all of its dependents (#535).
- SpellbookValidationError: no gating warning for an open contract any more (`GATING_WARNING_CODES` goes).

## Interface and failure modes
The class itself and the one right above it raise UnresolvedInputError (a MeldExecutionError) where they raised
SpellbookValidationError. After a link was cut, an object that exists already is handed out at once. An open contract no
longer shows as owing a check; `conjure(validation_warnings=True)` still lists it. After a check that raises, each class
above the broken one has an entry of its own.

## Same line elsewhere
`src_architecture.md`: the same passages where it states them. The source graph: the changed nodes.

## Validation
Each row of the plan's table as a test that fails first; a restart from the cache; every lifetime; every order of filling
the hole; a meld on another thread while a check runs.

## Unknowns
1. Left to the redesign (#531): while a whole check runs, melds on other threads can fail with internal errors (#392,
   #502); a second provider that arrives refuses nobody until a check runs.

## Also different in wave 5, so far (melder_1, on #497)
`nexus_frame_manager.py` changes too, so a room can end while Nexus is deactivated; only one thread ends a cluster, and
another `cleanup()` or `delete_cluster` returns at once; `elect_leader` on a cluster that is ending raises. To be
written where the wave's other patches say what a Rift's and a cluster's end do.
