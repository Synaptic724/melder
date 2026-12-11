# component_patch: Meld Resolution Runtime

## Metadata
- Patch ID: late_bind_compile_after_commit_2026_12_09
- Component: Meld Resolution Runtime
- Created: 2026-12-10T01:30:00Z

## Before
- `Meld._refuse_open_late_bind`'s MeldExecutionError ends "Meld again once that bind finishes; if the bind is
  refused, it is undone and '<Name>' is not bound."

## After
- The refusal is unchanged; its last clause says what a failed compile leaves now: the spell stays bound and broken,
  and its melds raise SpellbookValidationError. Comments that mention an unwind are corrected.

## Validation Expectations
- The late-bind refusal tests assert the new last clause; nothing else in the meld path changes.
