# architecture_patch

## Metadata
- Patch ID: union_annotation_sweep_2026_12_06
- Status: implemented at 0.2.8323; merged into src_architecture, src_components,
  tests_architecture, tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T12:10:40Z
- Updated: 2026-12-06T12:36:12Z

## Patch Scope and Non-Goals
- One change, one notch (0.2.8323), GitHub #357, on the owner's decision of 2026-12-06:
  - every PEP 604 union in an annotation of src/melder - 447 written as code in 37 modules and 5 spelled inside a
    quoted annotation, 452 in 40 modules - becomes `Union[...]`, or `Optional[...]` when it holds `None`, written
    by a deterministic codemod that proves each changed module's AST equal to the old one once annotation
    spellings are normalized;
  - the one `type: ignore` (`ULID_Factory.is_ulid`) and the four `from __future__ import annotations` (validation
    strategies) go, by hand;
  - a test pins the three rules over src/melder: no `|` union in an annotation, no `type: ignore`, no
    `from __future__ import annotations`.
- Non-goals (the owner's decision, 2026-12-06): `|` in docstrings (72 lines in 21 modules), left for later; the
  quoting of the 5 quoted annotations; tests/ and benchmarks/ code; #325's other rules; #324's map items.

## Changed-Components Matrix
| component | change_type | rationale | depends_on |
|---|---|---|---|
| Spellbook Core (Binding and Conjure) | modify | annotation spelling, 114 in 3 modules | none |
| Binding Pipeline (Bind, Spell, SpellIndex) | modify | annotation spelling, 35 in 3 modules (1 quoted) | none |
| Conduit Runtime (Normal and Lesser); ConduitWard and Contracts | modify | annotation spelling, 55 in 5 modules | none |
| Meld Resolution Runtime; DI Descriptors and Contract Sockets | modify | annotation spelling, 50 in 5 modules | none |
| SpellCompiler and Validation Pipeline | modify | annotation spelling, 15 in 7 modules (4 quoted); four future imports removed | none |
| Aether Singleton; AethericFrame Services; DevOps Control Plane | modify | annotation spelling, 28 in 6 modules | none |
| Crystallizer Root, Persistence Record, And Module-World Surfaces; MutationResearch Root | modify | annotation spelling, 92 in 3 modules | none |
| RiftSpace Workstation And Command Surface | modify | annotation spelling, 1 (the catalog text of `meld`'s signature changes) | none |
| Logging and Initialization Helpers; utilities | modify | annotation spelling, 62 in 7 modules; `is_ulid` loses its `type: ignore` | none |

## Interface and Boundary Deltas
- Evaluated annotations do not change: annotations are lazily evaluated on 3.14, and on 3.14.7 `Optional[X]`,
  `Union[A, B]` and the `|` forms evaluate to equal objects of one type (`typing.Union`, repr `X | None`).
- Annotation text changes where it is read as source: the room command catalog renders signatures with
  `annotationlib.Format.STRING`, so `meld`'s `override` and signature read `Optional[Union[dict, list, tuple]]` in
  `describe_command` and `describe_commands` (they read `Optional[dict | list | tuple]`); measured on a capability
  room before and after, its `tool_definitions()` entry is unchanged byte for byte.
- spell_ids of user subclasses: a spell_id digests the code of every non-standard-library class in a class's MRO,
  annotations' code included, so a user class that subclasses a Melder class changed here gets a new spell_id, as
  it does whenever a Melder base's code changes (its creation-cache bundle misses once). Measured before and after:
  subclasses of `ProtocolCrafter` and `SpellMap` move; a subclass of `Cleanable` (unchanged), a class holding
  `Conduit` as a class-level value and a plain class keep theirs. User code's own spell_ids do not move.
- `ULID_Factory.is_ulid` returns False for a non-str before calling `to_int` instead of catching the TypeError
  `to_int` raised for one: the same answer for every input.

## Cross-Component Invariants
- No annotation in src/melder spells a union with `|`, and src/melder holds no `type: ignore` and no
  `from __future__ import annotations`; the new test fails the suite when a change breaks either.
- A module the codemod changed has the AST it had, apart from annotation spelling and its `from typing import` line.

## Migration and Rollout Order
1. Ticket #357, this patch and the consumption mapping in its Notes.
2. The rule test, failing first on the unchanged tree with the GIL off.
3. The codemod (a dry run, then the write), the overlong lines wrapped by hand, `is_ulid` and the four future
   imports fixed by hand; the rule test passes.
4. Tests that pin the old spelling updated; one full run with the GIL off.
5. System documents remapped where lines moved, indexes regenerated, the graph re-extracted and reassembled; the
   release note, the notch (0.2.8323), the asset and bundle rebuild.

## Rollback Strategy
- Rollback trigger: a regression in a suite the change reaches that a spelling fix cannot explain.
- Rollback steps: revert the sweep's commits; nothing persisted depends on annotation spelling.
- Post-rollback verification: the suites the change reached pass again.

## Validation Expectations and Evidence Plan
- The codemod's equivalence check passes for all 40 modules before anything is written.
- The rule test fails on the unchanged tree (452 union annotations, 1 `type: ignore`, 4 future imports) and passes
  after.
- The full suite passes with the GIL off; the command catalog's JSON Schema for `meld` is unchanged.
- Evidence source: the Notes of #357; the codemod is kept at
  context_compass/artifacts/union_annotation_sweep_20261206/scripts/union_codemod.py.

## Ticket Coverage Map
- Epic: none
- Story: none
- Tasks: TASK-2026-12-06-union_annotation_sweep (#357); it closes #324's banned-union item and covers three of the
  seven rules #325 asks for.

## Unknowns and Decision Requests
- Decided 2026-12-06 (the owner): the scope and non-goals above; one notch for the whole sweep; the quoted
  annotations included; the rule test added; docstring unions later; #356 after this lands.
- DECISION_REQUEST: none open.

## Context / Handoff Summary
- What changed: all five steps of the migration order at 0.2.8323 (the Notes of #357); the full suite passes
  with the GIL off; 24 graph nodes changed only by spelling were re-accepted on the equivalence proof.
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
