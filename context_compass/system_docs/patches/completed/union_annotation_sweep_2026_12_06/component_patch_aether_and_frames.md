# component_patch_aether_and_frames

## Metadata
- Patch ID: union_annotation_sweep_2026_12_06
- Component: Aether Singleton (Global Runtime); AethericFrame Services; DevOps Control Plane
- Status: implemented at 0.2.8323; merged into src_architecture, src_components,
  tests_architecture, tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T12:10:40Z
- Updated: 2026-12-06T12:36:12Z

## Component Purpose and Boundary
- Current boundary: unchanged. The component's modules annotate unions with PEP 604 `|`, which the
  project's typing rules ban.
- Target boundary: unchanged; the same annotations spelled with `Optional`/`Union`.

## Before/After Behavior Summary
- Before: the modules below hold 28 annotations spelling a union with `|`.
- After: each is `Union[...]`, or `Optional[...]` when it holds `None` (`Optional[Union[...]]` for
  several members and None); members keep their text and order. The codemod proves each module's
  AST equal to the old one once annotation spellings are normalized; the only effects are the
  annotation text and the spell_id of a user class that subclasses a class changed here
  (architecture_patch, Interface and Boundary Deltas).

| module | annotations rewritten |
|---|---|
| `src/melder/aether/aether.py` | 16 |
| `src/melder/aether/aether_configuration.py` | 6 |
| `src/melder/aether/aether_configuration_builder.py` | 2 |
| `src/melder/aether/aetheric_frame/aetheric_frame.py` | 2 |
| `src/melder/aether/aetheric_frame/aetheric_frame_configuration.py` | 1 |
| `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_state.py` | 1 |

## Interface Deltas
- Inputs: none.
- Outputs: none.
- Error semantics: none.

## Notes on this component
- No line moves in these modules.

## State and Lifecycle Deltas
- None.

## Failure Mode Deltas
- None.

## Dependency and Ordering Constraints
1. The `from typing import` statement of each module gains the names the rewrite uses.

## Validation Expectations
- The codemod's equivalence check passes for every module above; the rule test finds no `|` union
  annotation, `type: ignore` or `from __future__ import annotations`; the component's suites pass
  with the GIL off.
- Evidence target: the Notes of #357.

## Unknowns and Open Decisions
- UNKNOWN: none.
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: the respelling above, proven by the codemod's equivalence check, with the rule test and the
  full suite passing with the GIL off (the Notes of #357).
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
