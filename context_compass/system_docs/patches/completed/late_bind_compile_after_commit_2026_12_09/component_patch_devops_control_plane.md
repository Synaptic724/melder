# component_patch: DevOps Control Plane

## Metadata
- Patch ID: late_bind_compile_after_commit_2026_12_09
- Component: DevOps Control Plane (ChangeControlManager)
- Created: 2026-12-10T01:30:00Z

## Before
- `_dispatch_commit_validator` remembered a bind request its structural validator refused
  (`_refused_bind_requests`), and `_default_abort_hook`, installed at construction, had the Spellbook unwind it.
- `_default_structural_validator` compiled a conjured Book's staged bind spells with no Phase-4 result and refused
  one already compiled broken; its notch branch compiled only never-compiled members.

## After
- `_dispatch_commit_validator` runs the structural validator, then the general validator, and remembers nothing.
- `_default_abort_hook` and `_refused_bind_requests` are retired and no default abort hook is installed: the abort
  slot is empty unless a caller sets one (`set_abort_hook`), as before 0.2.8316.
- `_default_structural_validator` acts for notch requests only; a bind request returns at once. Its notch branch is
  unchanged.

## State and Failure Deltas
- A bind commit can no longer fail on Phases 1-4; it fails only where any commit fails (the dirty marker, a general
  hook, the orchestrator).

## Dependency Ordering
- None changed.

## Validation Expectations
- Unit tests: a bind request's staged mutation compiles nothing; a notch request's still compiles a never-compiled
  member; no abort hook is installed by default; the dispatcher records nothing.
