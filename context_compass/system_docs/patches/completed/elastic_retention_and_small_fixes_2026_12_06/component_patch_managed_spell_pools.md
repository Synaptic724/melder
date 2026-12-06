# component_patch_managed_spell_pools

## Metadata
- Patch ID: elastic_retention_and_small_fixes_2026_12_06
- Component: Managed Spell Pools (ManagedSpellQuantity, ReleaseManagedSpell, ManagedSpellLease)
- Status: implemented at 0.2.8319-0.2.8322; merged into src_architecture, src_components,
  tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T09:57:24Z
- Updated: 2026-12-06T11:38:16Z

## Component Purpose and Boundary
- Current boundary: `ManagedSpellQuantity.__init__` sizes an elastic pool with `baseline_idle = min(20, limit)`,
  `max_idle = limit` and the base pool's default stretch, settle and decay; `_rebind_spell` re-sizes on other
  settings with the same formula.
- Target boundary: both read the Spell's five elastic options, falling back to those defaults where unset (#351).

## Before/After Behavior Summary
- Before: every elastic pool retains and decays the same way.
- After: a binding chooses its floor, headroom, pressure window and decay pace; limited_quantity and queue are
  unchanged (baseline = ceiling = limit, never stretching or decaying).

## Interface Deltas
- Inputs: the Spell's options (read, not re-validated).
- Outputs: `describe()` already reports the base pool's retention keys, now the effective values.
- Error semantics: none new (Bind refuses invalid options before a pool exists).

## State and Lifecycle Deltas
- Owned state changes: the base pool's retention fields are set from the options.
- Rebind (`cleanup_spell` then `bind` under the same spell_id): equal settings - the five options included - keep
  the pool as it is; other settings re-size it: baseline, ceiling, stretch, settle, decay percent and interval take
  the new effective values, the target restarts at the new baseline and the decay step is recomputed; nothing is
  destroyed.

## Failure Mode Deltas
- None.

## Dependency and Ordering Constraints
1. The defaults stay where they are (`_ELASTIC_BASELINE_IDLE`, the base pool's class defaults); the pool reads them
   for an unset option, so one place holds each default.

## Validation Expectations
- Unit, controlled clock: a pool built with each option shows it in `describe()`; stretch headroom, a shorter
  settle window and a faster decay change behaviour as specified; a rebind with other options re-sizes, with equal
  ones keeps the target.
- Component: an elastic binding with options leases and releases through a meld; its pool describes the options.
- Evidence target: #351's Notes.

## Unknowns and Open Decisions
- UNKNOWN: none.
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: the behaviour above, implemented with its tests.
- Remaining risks: none known.
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
