# component_patch: SpellSystemStates Registry

## Metadata
- Patch ID: late_bind_compile_after_commit_2026_12_09
- Component: SpellSystemStates Registry (and `SpellState`, RiskManager's refresh)
- Created: 2026-12-10T01:30:00Z

## Before
- Comments and docstrings name a refused window's unwind as one way a marked lineage leaves the registry.

## After
- Text only: a marked lineage leaves through `unregister_index` (a `cleanup_spell` or the Book's teardown) or loses
  its mark when its window ends. No code changes.

## Validation Expectations
- None (text only).
