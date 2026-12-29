<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# src_components_design.md: one entry for each part

It only says what the owner has signed off, and what is built. Worked in so far: one line of ConduitWard and
Contracts (#519).

The entries of ten parts are drafts. Each is a design patch in `system_docs/patches/active/`, and its checks are in
the same file. The folder has the number of the part's story. SpellCompiler and Nexus have no canvas yet, so they
are in `466_sort_the_design_docs`. The questions that are still open stand at the end of
`src_architecture_design.md`.

## C3 Components Catalog

### Component: ConduitWard and Contracts

- **Signed off:** 2026-12-29, #519 (D74), the lines below. The rest of the entry is a draft in
  `system_docs/patches/active/437_conduit_ward/`, and isn't signed off yet.
- **Promises:** a managed spell isn't transferred without its objects while one of them is out. An ordinary transfer
  takes the pool along, so what is out goes back into it. Not covered: an object given back by its class after its
  root ended, or after its spell was cleaned up and bound elsewhere, can still go into another pool, and so can one
  that the caller built.
- **What people see:** such a transfer raises before anything changes, and says how many objects are out.
- **Known differences:** none for these lines.
- **Why:** `decisions/INDEX.md`, D74. Built in Melder 0.2.8360.
