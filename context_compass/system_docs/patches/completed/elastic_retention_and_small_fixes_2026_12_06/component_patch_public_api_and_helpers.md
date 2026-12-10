# component_patch_public_api_and_helpers

## Metadata
- Patch ID: elastic_retention_and_small_fixes_2026_12_06
- Component: Public API and Runtime Guardrails; Logging and Initialization Helpers (utilities/helpers)
- Status: implemented at 0.2.8319-0.2.8322; merged into src_architecture, src_components,
  tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T09:57:24Z
- Updated: 2026-12-06T11:38:16Z

## Component Purpose and Boundary
- Current boundary: the package root exports `Pack` and `Package` from `utilities/helpers/package.py`, a callable
  wrapper no Melder runtime path uses (the root re-export is its only import in `src/melder`); `new_ulid()` encodes
  one Crockford character per 5-bit step.
- Target boundary: `Pack`, `Package` and their module leave Melder (#353, the owner's decision of 2026-12-06);
  `new_ulid()` encodes two characters per 10-bit step from a module-level table of 1,024 pairs (#355).

## Before/After Behavior Summary
- Before: `from melder import Pack, Package` works; `new_ulid()` takes 26 generator steps and a join.
- After: those imports raise ImportError; `new_ulid()` takes 13 lookups and a join and returns the same string for
  the same clock reading and random bytes.

## Interface Deltas
- Inputs: none.
- Outputs: the root's `__all__` loses `Pack` and `Package`; `docs/api.toml` loses both; the regenerated bind guard
  and agent-documentation manifests lose `Package`.
- Error semantics: ImportError / ModuleNotFoundError for the removed names (Breaking; release note remedy:
  `functools.partial` or a plain callable; MelderOps keeps its own copy).

## State and Lifecycle Deltas
- None. The pair table is an immutable tuple built at import (the module's alphabet tables live there already).

## Failure Mode Deltas
- None.

## Dependency and Ordering Constraints
1. MelderOps imports `Pack`/`Package` from melder in 23 src files: its agents integrate their own copy from the
   ticket filed in their tracker before they take a Melder release without it.
2. #355 lands only with a before/after measurement showing it faster, single-threaded and with several threads.

## Validation Expectations
- #353: the helper tests leave with the module; the agent-metadata test that parked `Package` is adapted; the asset
  rebuild's checks pass.
- #355: a contract test fixes the clock and random bytes and compares the pair encoding with the per-character
  encoding over many inputs; the existing ULID tests pass with the GIL off.
- Evidence target: the Notes of #353 and #355.

## Unknowns and Open Decisions
- UNKNOWN: none.
- DECISION_REQUEST: none.

## Context / Handoff Summary
- What changed: the behaviour above, implemented with its tests.
- Remaining risks: none known.
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
