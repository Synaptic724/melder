<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# tests_components_design.md: the checks for each part

It only has the checks of what the owner has signed off, and what is built. Worked in so far: two sets of checks
(#519, #464). The others stand in the design patches in `system_docs/patches/active/`, under "Its checks".

## C3 Components Catalog

### Component: ConduitWard and Contracts

**Signed off:** by the owner on 2026-12-29 (#519).

1. Transfer a managed spell without its objects while one is out. It's refused, and nothing has changed.
2. Give the object back, and transfer again. It goes through.
3. Transfer with the objects while one is out, and give it back. It goes into the moved pool.

### Component: SpellCompiler and Validation Pipeline

**Signed off:** by the owner on 2026-12-29 (#464).

1. `Report` asks for `Storage`, which is another name for `SqlStorage`. `FileStorage` is bound as well. Conjure, and
   end the program. Let `Storage` mean `FileStorage`, and conjure again. `Report` gets a `FileStorage`.
