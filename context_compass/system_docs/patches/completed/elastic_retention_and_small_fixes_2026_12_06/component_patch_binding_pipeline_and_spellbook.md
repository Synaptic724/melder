# component_patch_binding_pipeline_and_spellbook

## Metadata
- Patch ID: elastic_retention_and_small_fixes_2026_12_06
- Component: Binding Pipeline (Bind, Spell, SpellIndex); Spellbook Core (Binding and Conjure)
- Status: implemented at 0.2.8319-0.2.8322; merged into src_architecture, src_components,
  tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T09:57:24Z
- Updated: 2026-12-06T11:38:16Z

## Component Purpose and Boundary
- Current boundary: a managed binding takes four options (mode, limit, queue timeout, reset names), normalized once
  in `Bind._normalize_managed_options`, kept on the Spell and in its binding manifest.
- Target boundary: five more, valid only for `elastic` (#351): `managed_spell_baseline_idle` (int, 0..limit),
  `managed_spell_stretch_percent` (int >= 0), `managed_spell_settle_time_seconds` (finite number >= 0),
  `managed_spell_decay_percent_per_interval` (int 0..100) and `managed_spell_decay_interval_seconds` (finite number
  > 0). Each None by default, meaning the pool's default.

## Before/After Behavior Summary
- Before: an elastic pool's retention is fixed (baseline min(20, limit), stretch 0, settle 1800 s, decay 10% per
  600 s).
- After: a binding may set any of the five; Bind refuses them before any registry change on another existence, on
  another mode, with a wrong type or a bool, out of range, or a baseline above the limit, each message naming the
  remedy. The Spell exposes them (`managed_spell_baseline_idle`, ...), and `BindingManifest` records them.

## Interface Deltas
- Inputs: the five keyword-only options on `Spellbook.bind`, `Spellbook.bind_inactive`, `Bind.bind`,
  `SpellBinder.as_managed_spell_quantity` and `scan_bind` (whose native-key list gains them, so metadata cannot
  shadow them); `Spell.__init__` takes them normalized.
- Outputs: five read-only Spell and BindingManifest properties; `BindingManifest.describe()` lists them.
- Error semantics: ValueError / TypeError at bind, as for the four existing options.

## State and Lifecycle Deltas
- Owned state changes: the Spell and the manifest hold five more plain values (None or a number); the Spell deletes
  them at cleanup like the other managed fields.
- Hash: `BindingManifest.binding_hash` keeps `TAG` "v1-binding" and its twelve lines; an option's line
  (`<name>=<repr>`) is appended only when the option is set, so every existing binding keeps its hash.

## Failure Mode Deltas
- New failure modes: the five refusals above.
- Removed/changed: none.

## Dependency and Ordering Constraints
1. Validation runs after the mode and the limit are resolved (the options need both).
2. `Bind.spell_id_inspector` takes the target alone - a spell_id is the target's code (0.2.8257) - so it checks no
   bind option and gains none of the five (corrected 2026-12-06 at implementation: this said it gains them).

## Validation Expectations
- Unit: each refusal; an elastic binding's normalized values; the hash of an unset binding equals the hash the
  twelve-line formula gives; setting one option changes the hash; `scan_bind` and `SpellBinder` carry them.
- Evidence target: #351's Notes.

## Unknowns and Open Decisions
- UNKNOWN: none.
- DECISION_REQUEST: none (names mirror `AbstractElasticPool`'s parameters with the `managed_spell_` prefix the four
  existing options use).

## Context / Handoff Summary
- What changed: the behaviour above, implemented with its tests.
- Remaining risks: none known.
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
