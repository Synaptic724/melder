# Tests Components (C3/C2/C1)

## Metadata
- Doc ID: COMP-TESTS-2026-01-22
- Status: in_progress
- Owner:
- Created: 2026-01-22
- Updated: 2026-12-22T22:48:25Z

## Scope
This document defines C3 components, C2 subcomponents, and C1 code references
for tests under `tests/`. It complements `tests_architecture`, which owns the
layer boundaries, by describing the test components inside them, the shared
support layers they use, and the behaviour each surface protects.

Covered: the three pytest tiers CI runs (`unit`, `component`, `integration`); the
repository-tooling trees under `tests/unit/` that test the CI scripts and support
tools rather than `melder`; the locally collected experimentation tree and the
opt-in profiling scripts; the mock corpus; and the CI driver that runs the tiers.

## Documentation Quality Standard
This document is treated as durable context. It must be deep enough to recover
system understanding from a blank slate without handwaving.

Required rules:
- No vague summaries. Every claim must be grounded in source evidence or marked as unknown.
- Explicit entrypoints and method-level call flows for important test behavior.
- Explicit ownership and cleanup for shared harnesses.
- Tier boundaries must match the real test tree.

## Indexing
This document is AUTHORED. Its only generated companion is its index
(`tests_components_index`), rebuilt in the SAME pass as any edit by the
documentation tooling that maintains these documents. The commands live with that
tooling, not here: this document ships with the code and the tooling does not.

The navigable unit is the H3 `### Component: <Name>` entry.
`## C3 Components Catalog` is a CONTAINER - it indexes as a range spanning every
component beneath it, so select a component, never the catalog.

Consume it by slicing a named section rather than reading it whole, and verify the
index proof (line count, line ending, content hash) before trusting a range.

This index was STALE for an extended period before 2026-08-02 - 140 recorded lines
against a live 767 - so every range it returned was wrong while still parsing.
Regenerate on mismatch; never eyeball an offset.

### Verifying the cited test paths and ranges in this document

THIS SIDE HAS NO GRAPH. `src_graph_index.md` is built from the source tree, so
every source-side citation gets a free resolution check and NOTHING here does.
A renamed or deleted test file leaves a citation that still parses and points
nowhere, and a range that drifts inside a file that still exists is invisible
even to an existence check. That is why the instructions require ranges to be
REMEASURED every pass rather than carried forward.

Run this after any pass that touches the test tree or this document:

```bash
python - <<'EOF'
import pathlib, re

here = pathlib.Path.cwd().resolve()
root = next((p for p in (here, *here.parents) if (p / "tests").is_dir()), here)
docs = next(p for p in (pathlib.Path("system_docs"), pathlib.Path("."))
            if list(p.glob("tests_*.md")))

CITE = re.compile(r"`?((?:tests|src)/[A-Za-z0-9_/.]*\.py):(\d+)(?:\s*-\s*(\d+))?`?")
PATH = re.compile(r"`((?:tests|src)/[^`]+\.py)`")

for doc in docs.glob("tests_*.md"):
    if doc.name.endswith("_index.md"):
        continue
    text = doc.read_text(encoding="utf-8")

    # 1. every cited path exists. Globs are statements about a set, not
    #    citations, so they are skipped rather than reported.
    for i, line in enumerate(text.split("\n"), 1):
        for p in PATH.findall(line):
            if "*" in p or "?" in p:
                continue
            if not (root / p).exists():
                print("MISSING", doc.name, i, p)

    # 2. every path:line range is in bounds
    for i, line in enumerate(text.split("\n"), 1):
        for m in CITE.finditer(line):
            f = root / m.group(1)
            if not f.exists():
                continue
            n = len(f.read_bytes().decode("utf-8", "replace").splitlines())
            s = int(m.group(2)); e = int(m.group(3) or m.group(2))
            if s < 1 or e > n or s > e:
                print("OUT OF BOUNDS", doc.name, i, m.group(0), "file has", n)

    # 3. every C1 record's end_line still matches the file on disk. This is the
    #    check that catches drift, and the one nothing else here can do.
    cur = None
    for i, line in enumerate(text.split("\n"), 1):
        m = re.match(r"^- path: `([^`]+)`", line)
        if m:
            cur = m.group(1); continue
        if cur:
            m2 = re.match(r"^\s+end_line:\s*(\d+)", line)
            if m2:
                f = root / cur
                if f.exists():
                    n = len(f.read_bytes().decode("utf-8", "replace").splitlines())
                    if int(m2.group(1)) != n:
                        print("STALE RANGE", doc.name, i, cur, m2.group(1), "->", n)
                cur = None
EOF
```

Measured ranges in this repository go stale FAST - a re-verification on 2026-08-03
found sixteen source-side ranges that had been green earlier the same day. A
range here is true as of its `verified_at` stamp and no longer.

## DO NOT ASSUME / Unknowns Gate
Rule: No Unverified Claims.
Any statement that is not directly supported by evidence must be treated as UNKNOWN.

If not evidenced => UNKNOWN.

## Unknowns
- RESOLVED 2026-09-26 (was UNKNOWN: external CI ownership of suite
  partitioning/sharding, blocked while the checkout had no in-repo `.github/`
  workflow config). CI is in the repository and does not shard: each OS/Python
  cell runs `tests/unit`, `tests/component` and `tests/integration` in one pytest
  process through `.github/scripts/run_runtime_tests.py`. See
  `### Component: Pytest Runner And Path Bootstrap`.
- RESOLVED 2026-10-05 (was UNKNOWN: which Python releases a given CI run tested, because
  the matrix was discovered per run). The tree records them: one manifest per exact
  release under `.github/python/tests/` (3.14.0 through 3.14.8) builds the matrix with no
  network lookup, so "passes in CI" names exactly the manifests at that commit.
- UNKNOWN: whether six tracked `bundle.json` files under
  tests/unit/melder/utilities/_caching_system_tmp_load_*/ are fixtures or leftovers.
  Why it matters: no test references those directories, so they are dead
  fixtures or committed droppings of the cwd-relative cache tests.
  Where to investigate: `tests/unit/melder/utilities/test_caching_system.py` history.
  Current status: raised to the owner; not changed.
- UNKNOWN: whether the 140 tracked `.py` files under
  tests/experimentation/_physical_to_synth_swap_tmp/ and
  tests/experimentation/_synthetic_edge_tmp/ should be in the repository.
  Why it matters: they are case packages the two synthetic-module benches write
  (50 of the tree's 57 `__init__.py` files). The benches create a fresh suffixed or
  uuid-named directory per case, so no run reads the tracked copies back; they only
  inflate the tree and its file counts.
  EVIDENCE:
  - tests/experimentation/physical_to_synthetic_module_swap_semantics_testbench.py:109-123
  - tests/experimentation/unittest_synthetic_module_edge_cases_testbench.py:62-65
  Where to investigate: the two benches' teardown and the commits that added the
  directories.
  Current status: raised to the owner; not changed.

## Table of Contents
- Scope
- Documentation Quality Standard
- Indexing
- DO NOT ASSUME / Unknowns Gate
- Unknowns
- Component Template
- C3 Components Catalog
- C2 Subcomponents Catalog
- Method-Level Call Flows (C1)
- C1 Code Map (Core)
- Diagrams
- Information Sources
- Open Questions
- Context / Handoff Summary

## Component Template
Each component entry includes:
- Purpose
- Responsibilities
- Protects (added 2026-09-26: the behaviour a regression in this surface breaks,
  so an entry cannot describe a harness without naming what it guards; C2
  clusters carry the same line)
- Inputs
- Outputs
- Owned State
- Lifecycle/Cleanup
- Concurrency/Threading
- Invariants/Guarantees
- Failure Modes
- Observability
- Extension Points
- Key Files (C1)

## C3 Components Catalog

### Component: Pytest Runner And Path Bootstrap
Purpose:
- Start the suite from the repo root and bind test imports to `src/`; in CI, run
  the three tiers on a verified free-threaded interpreter.

Responsibilities:
- Define collection through `[tool.pytest.ini_options]` in `pyproject.toml`:
  `testpaths = ["tests"]`, a `norecursedirs` list (`benchmarks`, `Plans`,
  `context_compass`, `UX_and_AIX_experiences`, `performance_hunt`, `profiles`,
  `build_scripts`, `.venv`, `.venv_new`, `__pycache__`, `__melder_cache__`) and the
  two declared markers `integration` and `component`.
- Prepend `src/` and the project root to `sys.path` through `tests/conftest.py`;
  the second lets `import tests.mocks...` and the `tests/_*_support` modules
  resolve under a bare `pytest`, not only under `python -m pytest`.
- In CI, `run_runtime_tests.py` `main` runs `tests/unit`, `tests/component` and
  `tests/integration` in one `pytest.main` call with a JUnit report, adding
  `--cov=melder --cov-branch` into one XML only when `--coverage-report` is given.

Protects:
- that tests import the workspace `src/`, never an installed `melder`
- that a CI result comes from a 3.14+ free-threaded build with the GIL off for the
  whole run: `require_free_threading` raises before `pytest.main` and again after
  it, so an import or plugin that re-enabled the GIL fails the run
- that the driver's exit code is pytest's exit code, never masked by reporting

Inputs:
- `pyproject.toml`; the local filesystem layout
- CI: `--report` (JUnit path), optional `--coverage-report`, and `PYTHON_GIL=0`,
  which the workflow sets for the test process

Outputs:
- one import path for local `melder` code; collection rooted at `tests/`
- CI: JUnit XML on every run; coverage XML when requested

Owned State:
- two `sys.path` entries, each inserted only when absent; no runtime state

Lifecycle/Cleanup:
- bootstrap runs once when pytest imports the root conftest; the CI runtime check
  runs in the same process before and after `pytest.main`

Concurrency/Threading:
- no threads of its own; the driver's contract is the process's threading posture
  (free-threaded build, GIL disabled), not test concurrency

Invariants/Guarantees:
- local tests target local `src/`
- collection never enters a `norecursedirs` tree; the list names no `codex*` entry
  (an earlier revision of this entry claimed worktrees were excluded - they are not)
- CI never shards: one pytest process per OS/Python cell runs all three tiers, and
  `tests/experimentation/` is not among them

Failure Modes:
- broken path bootstrap: import failure or a wrong-package import
- `RuntimeError` from the driver naming the required runtime (3.14+ free-threaded,
  `PYTHON_GIL=0`), before or after the run
- a new top-level tree with Python that is not in `norecursedirs` is collected
  silently

Observability:
- pytest import/collection output; the JUnit report of each CI cell

Extension Points:
- markers or options in `pyproject.toml`; tier arguments in the driver

Key Files (C1):
- `pyproject.toml`
- `tests/conftest.py`
- `.github/scripts/run_runtime_tests.py`
- `.github/workflows/test-runtime.yml`

### Component: Shared Test Support And Matrix Fixtures
Purpose:
- Provide reusable runtime support surfaces so tests do not duplicate
  descriptor/viewer fixtures, frame-posture helpers, compiler/codegen helpers,
  and experimentation setup inline.

Responsibilities:
- Build descriptor/compiled-surface/viewer fixtures for viewer and ACL tests.
- Provide reusable frame-posture configuration helpers for runtime-heavy
  spellbook, conduit, crystallizer, and mutation-research tests.
- Provide reusable codegen/compiler doubles and phase-runner helpers for
  codegen-system and spell compiler test lanes.
- Provide reusable static and capability room integration benches.
- Provide reusable synthetic-module and importlib experiment runners that the
  crystallizer component/integration tests wrap as stable cases.
- Resolve manifest placeholders and turn-script references for JSON-driven
  integration tests.
- Order two `cleanup()` callers for the cleanup-recheck tests by events, never by timing
  (`tests/_cleanup_recheck_support.py`, 2026-11-08).
- Give the one-active-spell-per-address tests their five address shapes and a world of dynamic-frame Books and
  roots that cleans itself up (`tests/_one_active_spell_per_address_support.py`, catalogued 2026-11-08).

Protects:
- that viewer and ACL tests at all three tiers assert against one descriptor and
  compiled-surface shape: `_nexus_viewer_matrix_support.py` is imported by 38 unit,
  18 component and 6 integration files, so a projection change fails every tier
  together instead of drifting in one
- that static and capability room behaviour is proven on real runtime stacks (the
  Rift JSON benches), not on mocks
- that every annotation in `src/melder` stays evaluable on 3.14
  (`_annotation_audit_support.py`, enforced by
  `tests/unit/melder/test_annotation_integrity.py`)
- that one object stays one spell where a test needs a second registration of "the same" class
  (`_spell_identity_test_support.py`, 0.2.8257): `version_of` builds a version of it - a subclass with the
  same name, qualname and module and the class-level values given - whose code, and so spell_id, differs
  while every lookup by name reads the original's; a test that restores or grafts the version defines a
  module-level class instead, because a runtime class cannot be imported by its qualname
- that a cleanup's inner `_cleaned` recheck is proven on a fixed interleaving (`_cleanup_recheck_support.py`,
  2026-11-08; GitHub #269): the second caller is past the outer check and about to block on the lock while the
  first still holds it, on every run rather than when a race lines up; with the recheck removed, the tests
  GitHub #269 tried failed every time (the FrameLink contract's 20 of 20, four others 10 of 10). It replaced the
  hand-made `_CoordinatedLock` of 32 tests in 30 unit files, whose handshake could lose its signal (see
  `### Subcomponent: Cleanup Recheck Handshake Support`)
- that the rule of one active spell per address is pinned for every way two spells claim one address
  (`_one_active_spell_per_address_support.py`, 0.2.8279-0.2.8280): `AddressShape` gives three classes - X, Y and
  W, each its own code and spell_id - at one normalized `(frame_key, binding_key)` in five shapes: S-category
  ('Reports', 'reports', 'REPORTS'), S-protocol (`Greeter`), S-protocol-homonym (a second Protocol named
  `Greeter`), N-scope (three bare `Report` classes in three scopes) and N-case (`Report`, `report`, `REPORT`).
  The classes are module-level, so a graft hydrates a recorded one by its qualname (see
  `### Flow: One Active Spell Per Address World`)

Inputs:
- descriptor payload builders
- compiled ACL surface builders
- runtime objects (`Aether`, `Spellbook`, `Conduit`, `Nexus`, `Rift`)

Outputs:
- `FrameViewer` fixtures
- real room harnesses
- manifest-driven JSON dispatch helpers

Owned State:
- bench-local runtime objects and manifests

Lifecycle/Cleanup:
- harnesses explicitly cleanup owned spellbooks/conduits/rifts
- the cleanup-recheck handshake owns nothing to clean: one instance serves one `run`, and its two threads have
  ended, or are reported alive, when `run` returns or raises
- `AddressWorld` keeps every Book and root a test builds; `teardown` cleans the roots last first, then the
  Books, and a cleanup failure propagates to fail the test. `reset_address_world` resets the utility system,
  Nexus, Crystallizer and Aether and boots a fresh Aether bound to `Spellbook._aether` and `Conduit._aether`

Concurrency/Threading:
- no independent worker model; relies on runtime objects under test - except `CleanupRecheckHandshake.run`
  (2026-11-08), which starts two daemon threads per run, the second only once the first holds the lock, and
  joins both within `JOIN_SECONDS`

Invariants/Guarantees:
- support modules are deterministic and fixture-oriented, not production code
- the static/capability benches are real-runtime, not pure mocks

Failure Modes:
- stale singleton state if reset fixtures are bypassed
- broken placeholder resolution if manifest/turn paths drift
- a failed cleanup handshake says why in its AssertionError: the first caller never took the lock (the cleanup
  did not take `_lock`, or the object was already cleaned), the second never reached it within `WAIT_SECONDS`,
  a caller still ran after `JOIN_SECONDS`, or a caller raised (chained from the first error)

Observability:
- visible through parametrized matrix and turn-script test results

Extension Points:
- new room-mode benches
- additional viewer/ACL matrix builders

Key Files (C1):
- `tests/_frame_posture_test_support.py`
- `tests/_codegen_system_support.py`
- `tests/_nexus_viewer_matrix_support.py`
- `tests/_annotation_audit_support.py`
- `tests/_spell_identity_test_support.py`
- `tests/_cleanup_recheck_support.py`
- `tests/_one_active_spell_per_address_support.py`
- `tests/component/melder/spellbook/compiler_test_helpers.py`
- `tests/component/melder/spellbook/spell_compiler_runtime_test_support.py`
- `tests/integration/melder/aether/rift/static_rift_json_testbench_support.py`
- `tests/integration/melder/aether/rift/capability_rift_json_testbench_support.py`
- `tests/experimentation/unittest_synthetic_module_edge_cases_testbench.py`
- `tests/experimentation/physical_to_synthetic_module_swap_semantics_testbench.py`

### Component: Unit Test Suite
Purpose:
- Validate isolated contracts for runtime classes, descriptors, ACL surfaces,
  spellbook internals, utilities, the package-root surface and build assets; in
  three separate trees, the repository tooling that qualifies and ships the package.

Responsibilities:
- Cover `melder/aether`, `melder/crystallizer`, `melder/mutation_research`,
  `melder/spellbook`, `melder/utilities` and `melder/build_assets`, plus twelve
  package-root modules directly under tests/unit/melder/ (recounted 2026-11-08; it read nine).
- Cover repository tooling that is not `melder`: the CI scripts under `.github/scripts/`
  (`github_workflows`), the LLM support bundle builder (`llm_support`) and the
  architecture-docs tool (`architecture_and_design`), whose tree since 2026-11-08 also checks the design
  pages' lifetime list against the live `Existence` enum and since 0.2.8323 src/melder's three typing rules
  (GitHub #357).
- Exercise direct API and lifecycle/error-path behavior.
- Reset singleton runtime surfaces around runtime-heavy files, and boot a fresh
  `Aether()` after each reset.

Protects:
- per-class contracts - returns, raises and cleanup - so a regression fails beside
  the class that caused it rather than inside a stack test
- the package-root contract: every `__all__` name resolves to its concrete-path
  object, internal classes stay unbindable, the version and build-asset stamps
  agree (see `### Subcomponent: Package Root Unit Cluster`)
- the release gates in the CI scripts: fail-closed routing, candidate and source
  identity, distribution contents, the free-threaded runtime gate and the provenance
  of what the release candidate and the release upload (see `### Subcomponent: Repository Tooling Unit Cluster`)
- race fixes, as deterministic stand-ins for the concurrent writer (see
  `### Flow: Concurrent-Writer Stand-In`)
- managed spells (0.2.8241-0.2.8246, 0.2.8254): the member and its Phase 6 rank, the bind options with their
  refusals and the ids they leave alone, the pool in each mode and its rebind, the release registry and the lease,
  the plans' managed sites and the owner stamp through an ownership transfer (see
  `### Subcomponent: Managed Spell Pools Unit Cluster` and the spellbook clusters)
- the control plane's capability flag (0.2.8247): `SpellState.non_resolvable`, the registry's published set of
  flagged lineages and RiskManager's Book flag that leaves them out (see
  `### Subcomponent: DevOps Control Plane Unit Cluster`)
- conjure's wiring of the versions parked before it (0.2.8248): each parked version gets the active loop's owner
  stamp and nothing else, under the Book lock, a raising stamp logged (see
  `### Subcomponent: Spellbook Runtime And Binding Unit Cluster`)
- the public notch target (0.2.8249): `notch_spell` resolving a version id through the Book, passing an owned
  `spell` through, and refusing every malformed or foreign target with nothing started, the in-window re-check
  included (see `### Subcomponent: Spellbook Runtime And Binding Unit Cluster`)
- contract consumers and dependents following a provider change (0.2.8250): the registry's downstream walk from
  a notch and from every contract mark (see `### Subcomponent: DevOps Control Plane Unit Cluster`); the borrower
  Book's contract marks and the meld gate without the per-meld contract scan, with its catch-up of stale
  dependencies (see `### Subcomponent: Spellbook Runtime And Binding Unit Cluster`); and the lost-provider
  report, Phase 4's warning (see `### Subcomponent: Spellbook Compiler Unit Cluster`) shown as the spell's
  reason (see `### Subcomponent: Utilities Unit Cluster`)
- the Rift rooms' lookups by spell_id (0.2.8253): a spell_id or a source id answers the version it names, never
  the one its index has active - the capability room through the owner Book, the static room by melding only
  that version - the refusals name what was asked, and the index path and the spell-index ACL hold (see
  `### Subcomponent: Aether/Nexus/Rift Unit Cluster`)
- an index's binding (0.2.8273): a SpellIndex records its first version's kind of spellframe and address and
  admits only a version bound the same way, the frame's address claim moves by compare-and-set, and a record
  older than 5.0.0 is refused (see `### Subcomponent: Spellbook Runtime And Binding Unit Cluster`,
  `### Subcomponent: Aether/Nexus/Rift Unit Cluster` and `### Subcomponent: Crystallizer Unit Cluster`)
- a store's slots by binding (0.2.8274): `Spell.store_key`, the shelf a store keeps per spell_id and every
  writer that files a key on it, the count and the purge over the shelf, extract and restore by key, and the
  emitted plans, doors and solo executors filing under the store key (see
  `### Subcomponent: Aether/Nexus/Rift Unit Cluster`, `### Subcomponent: Spellbook Runtime And Binding Unit
  Cluster` and `### Subcomponent: Spellbook Compiler Unit Cluster`)
- a refused creation-cache save (0.2.8266): `CachingSystem.emit()` reports it as False, never raising OSError,
  and leaves no temp file; the Book's save seam, the explicit save and the conjure-end save pass the refusal on
  with the emit flag left cleared (see `### Subcomponent: Utilities Unit Cluster` and
  `### Subcomponent: Spellbook Runtime And Binding Unit Cluster`)
- a cleanup's inner `_cleaned` recheck, in 34 tests in 31 files (32 in 30 until GitHub #271) that drive two real
  callers in an order the shared handshake fixes by events (2026-11-08; see `### Flow: Cleanup Recheck Handshake`)
- the FrameLink lifecycle races (GitHub #271, 0.2.8288): the contract's cleanup keeps `_lock` as a tombstone -
  FrameLink's deletes it again, by the owner's decision of 2026-11-08 (it read "a cleanup keeps `_lock`") - and
  the contract's lock-guarded reads check `_cleaned` again under it, pinned by single-thread stand-ins and the
  shared handshake (see `### Subcomponent: Aether/Nexus/Rift Unit Cluster`)
- what ships and what the design pages name (2026-11-08): no scratch-named module in the package (0.2.8284;
  see `### Subcomponent: Package Root Unit Cluster`) and both lifetime design pages naming every `Existence`
  member (see `### Subcomponent: Repository Tooling Unit Cluster`)
- a class lookup hidden by a frame (0.2.8281): Phase 4's HIDDEN_PROVIDER refusal, the renderer its texts share,
  and the empty class list's and UnresolvedInputError's texts naming where the class is bound (see
  `### Subcomponent: Spellbook Compiler Unit Cluster` and `### Subcomponent: Utilities Unit Cluster`)
- the elastic pool's retention as bind options (0.2.8322, GitHub #351): Bind's refusals and normalization, the
  Spell's properties and manifest, `scan_bind` and `SpellBinder`, and the pool's sizing, stretch, pressure window
  and decay on a fake clock with its rebind (see `### Subcomponent: Managed Spell Pools Unit Cluster` and
  `### Subcomponent: Spellbook Runtime And Binding Unit Cluster`); the crystal's record 5.1.0 keys (see
  `### Subcomponent: Crystallizer Unit Cluster`)
- `new_ulid()`'s pair encoding, byte for byte the per-character one (0.2.8320, GitHub #355), and its per-thread
  minting - one `os.urandom` draw per 256 ids, a batch per thread, a fresh batch after a reset or a fork (0.2.8326,
  GitHub #360; see `### Subcomponent: Utilities Unit Cluster`)

Inputs:
- local runtime classes and helper fixtures; `MagicMock` collaborators where the
  unit is one class (the conduit conftest stubs the Spellbook, Aether, DevOps
  manager, conduit cloud and frame around real `Conduit` objects)
- CI scripts loaded by file path through `tests/unit/github_workflows/conftest.py`,
  without booting Melder

Outputs:
- direct contract assertions with minimal external wiring

Owned State:
- test-local fixtures only, except twelve `CachingSystem` tests that write cwd-relative
  tests/unit/melder/utilities/_caching_system_tmp_* directories which survive runs
  (TREE ARTIFACTS in `tests_architecture`)

Lifecycle/Cleanup:
- runtime-heavy files use autouse fixtures that reset `AetherUtilitySystem`, `Nexus`
  and `Aether`, then boot `Aether()` and bind it to `Spellbook._aether`, both before
  and after each test (`tests/unit/melder/aether/conduit/conftest.py:65-85`); a reset
  alone boots nothing (see `### Flow: Singleton Reset And Re-Boot`)

Concurrency/Threading:
- direct coverage of the synchronization primitives (creation gate and controller,
  load gate, phase scheduler, latches, switches, weak concurrent containers);
  `test_abstract_elastic_pool_multithreaded.py` runs threads against the pool, and the managed pool and the
  release registry each have a multithreaded file of eight barrier-released threads (see
  `### Flow: Managed Pool Stress Under Eight Threads`); a race in larger code is pinned by a stand-in, not by
  threads; the 34 cleanup-recheck tests (32 until GitHub #271) do start two real callers, in an order the shared
  handshake fixes by
  events, not by timing (see `### Flow: Cleanup Recheck Handshake`)

Invariants/Guarantees:
- unit tests stay close to class/method behavior
- the densest tier: 590 `test_*.py` modules among 593 `.py` files (recounted 2026-12-22 for 0.2.8346, which added
  the resolution run's results module; it read 589 among 592, recounted 2026-12-20 for 0.2.8345, which added
  the callback-error modules of WeakRefNode and the three weak containers and the registry's public-reads module;
  it read 584 among 587, recounted 2026-12-20 for 0.2.8343, which added the registry's no-swallow module; it read
  583 among 586, recounted 2026-12-19 for 0.2.8341, which added
  the claim table's extension module; it read 582 among 585, recounted 2026-12-17 for 0.2.8338, which added
  the two DevOps unit modules; the modules landed between 0.2.8325 and 0.2.8337 were not counted here; it read 567
  among 570, recounted 2026-12-06 for 0.2.8325, which added
  the `spell_id_for` module; 566 among 569 for 0.2.8324, which added the spell-ID collision error's module; 565
  among 568 for 0.2.8323, which added the source-rules module; 564
  among 567 for 0.2.8319-0.2.8322, which removed the eight `Pack`/`Package`
  modules and added six; it read 555 among 558 at 0.2.8301, recounted
  2026-11-09 with the Rift gate thread-tickets module, and 554 among 557 on 2026-11-08; eleven modules landed
  between 0.2.8301 and this pass uncounted)
- CI-script tests never import `melder`; each script is loaded as a standalone module

Failure Modes:
- singleton leakage, or a SINGLETON VOID (a reset without a re-boot), makes a test
  pass alone and fail after another file
- stale cwd-relative cache directories survive between runs

Observability:
- direct pytest failures on contract mismatch

Extension Points:
- new subsystem-level direct contract tests; a new CI script gets a loader fixture
  in the github_workflows conftest

Key Files (C1):
- `tests/unit/melder/aether/conduit/conftest.py`
- The aether tree carries 250 `test_*.py` modules beneath these (recounted 2026-12-20 for 0.2.8345, with the
  registry's public-reads module; it read 249, recounted 2026-12-20 for 0.2.8343, with the
  registry's no-swallow module; it read 248, recounted 2026-12-19 for 0.2.8341, with the claim
  table's extension module; it read 247, recounted 2026-12-17 for 0.2.8338, with its two
  DevOps modules; it read 233, recounted 2026-12-06, one of them the elastic
  retention pool module of 0.2.8322; it read 225 from 2026-11-09, 224 before the Rift gate thread-tickets
  module); they are the CONTENT of this component rather than its key surfaces, and are counted here
  rather than cited so the core set stays a set an agent can verify.
- No harness or support module of its own; the 51 test_*.py modules (recounted 2026-12-06; it read 49) in
  tests/unit/melder/crystallizer/ depend only on the shared surfaces at tests/ and the scoped
  conftests named in `tests_architecture.md`. Paths in this bullet are written
  WITHOUT backticks because they are directories - descriptive, never citations.
- No harness or support module of its own; the 23 test_*.py modules (recounted 2026-12-06; it read 21) in
  tests/unit/melder/mutation_research/ depend only on the shared surfaces at tests/ and the scoped
  conftests named in `tests_architecture.md`. Paths in this bullet are written
  WITHOUT backticks because they are directories - descriptive, never citations.
- `tests/unit/melder/spellbook/spell_compiler/support/compiler_test_support.py`
- The spellbook tree carries 180 `test_*.py` modules beneath these (recounted 2026-12-06: it read 176, and the
  four elastic retention modules of 0.2.8322 joined); they are the
  CONTENT of this component rather than its key surfaces, and are counted here
  rather than cited so the core set stays a set an agent can verify.
- No harness or support module of its own; the 49 test_*.py modules (recounted 2026-12-06: it read 56; the eight
  `Pack`/`Package` modules left with their module at 0.2.8321 and `test_ulid_factory.py` joined at 0.2.8320) in
  tests/unit/melder/utilities/ depend only on the shared surfaces at tests/ and the scoped
  conftests named in `tests_architecture.md`. Paths in this bullet are written
  WITHOUT backticks because they are directories - descriptive, never citations.
- The 3 test_*.py modules in tests/unit/melder/build_assets/ and the 12 package-root
  modules directly under tests/unit/melder/ are cited in their C2 clusters: ten in the Package Root
  cluster and `test_cleaned_enum_contracts_656.py` and `test_cleaned_strenum_657.py` under the Native Enum
  and Cached Terminal State Contracts component (the second since 2026-11-08; it read "in no cluster yet").
- `tests/unit/github_workflows/conftest.py`
- The repository-tooling trees carry 14 `test_*.py` modules (github_workflows 10,
  llm_support 1, architecture_and_design 3), cited in their C2 cluster.

### Component: Component Test Suite
Purpose:
- Exercise small, real slices of the system where unit tests are too narrow
  and full integration would be too expensive.

Responsibilities:
- use real core objects
- stub or mock external collaborators where needed
- validate internal contracts that span multiple objects

Protects:
- seams inside one subsystem, with real objects: descriptor/ACL publication and
  cleanup, crystallizer graph extraction over real module graphs, the
  mutation-research root on a real Aether, bind/configuration/contract/cache
  behavior of a real Spellbook, compiler phases through real conjures (key-set
  plans, cache restage, spell ids across two interpreters), creation-gate drains
  and load-gate/scheduler composition
- the agent text reader against the real packaged documents rather than generated
  fixtures (`test_agent_text_reader_component.py`)
- managed objects leased and given back through real melds, injections and `Conduit.managed_spell_meld`
  (0.2.8245; see `### Subcomponent: Aether Component Cluster`)
- the exact lookup by spell_id on a real Book (0.2.8253): every spell_id answers its own Spell through each
  move between the Book's maps, by single-key reads (see
  `### Subcomponent: Spellbook Runtime And Binding Component Cluster`)
- an index keeps its first binding on a real Book (0.2.8273): staging and index moves refuse a version bound
  another way with nothing registered or moved, and a notch never takes an address another spell holds (see
  `### Subcomponent: Spellbook Runtime And Binding Component Cluster`)
- a store's slots by binding through real melds (0.2.8274): a class bound again under another binding meets an
  empty slot and each object is disposed with its own methods, while purge, the probes, `meld_existing_spell`
  and an ownership transfer act on the slots they should (see `### Subcomponent: Aether Component Cluster`)
- a refused creation-cache save through every kind of meld door (0.2.8266): the meld returns its object, a
  managed lease comes back and a spellspace meld returns, the save refused at its rename or its temp write
  (see `### Subcomponent: Aether Component Cluster`)
- the notch seam checking its incoming version before anything moves (0.2.8285): a target disposed after the
  conduit's check, one `cleanup_spell` is still disposing, or one parked in another index is refused, and the
  index keeps serving its active version (see
  `### Subcomponent: Spellbook Runtime And Binding Component Cluster`)
- one answer for a waiting class consumer and its late twin (0.2.8281): a provider bound bare wakes both; one
  filed under a frame refuses both with HIDDEN_PROVIDER while the frame's own consumer wakes (see
  `### Subcomponent: Aether Component Cluster`)
- the mediator plane as a real slice and under real threads, and the change-control transaction surface on a
  live frame (catalogued 2026-11-08; see `### Subcomponent: Aether Component Cluster`)
- two Rift races on a real Nexus (0.2.8289, GitHub #274): two attaches of one frame keep one contract and one
  target-frame budget count, and an attach overtaken by `Nexus.remove_rift` after its reservation, or a projection
  refresh after its sets were built, gives back its reservation or cleans its fresh sets and raises the cleaned
  RuntimeError (corrected 2026-11-08: the two windows were unnamed; the Rift's class docstring now names them) (see
  `### Subcomponent: Aether Component Cluster`)
- agents sharing one Rift while it is removed (0.2.8290-0.2.8291, GitHub #274): agent code - a workstation target,
  a target method, the engine call of a codegen script - waits on another agent's command of the room without
  freezing, a target selected while `cleanup_target` ran stays selected, `Nexus.remove_rift` finishes beside an
  agent mid-command, a weak binding's collection event and a `link_frame` refresh, and an attach landing inside the
  removal keeps no budget count (see `### Subcomponent: Aether Component Cluster`)
- a lesser torn down for good leaving its parent's registry and the id lookup on real roots (0.2.8319, GitHub
  #354), and an elastic binding's retention settings reaching its live pool through a real dynamic Book (0.2.8322,
  GitHub #351) (see `### Subcomponent: Aether Component Cluster`)

Inputs:
- small real runtime slices
- controlled fake/stub collaborators

Outputs:
- slice-level behavioral assertions

Owned State:
- test-local slices and stubs; component cache tests write under the package
  directory (TREE ARTIFACTS in `tests_architecture`)

Lifecycle/Cleanup:
- follows the same singleton reset-and-re-boot discipline when runtime objects are
  involved

Concurrency/Threading:
- no parallel harness layer of its own; the synchronization component files start
  threads to prove that a gate drain waits for tickets in flight
  (`tests/component/melder/utilities/synchronization/test_creation_gate_component.py`), and the Rift
  agents-and-teardown module starts one daemon thread per agent, ordered by `threading.Event` handshakes set at
  fixed points and joined within 5 s, so a deadlock fails its test instead of hanging the suite
  (`tests/component/melder/aether/test_rift_component_agents_and_teardown_do_not_deadlock.py`, 0.2.8290-0.2.8291);
  the Rift gate-drain module does the same and adds one bounded observation window (0.5 s) in which a removal or
  a cleanup that must wait for an agent inside gets the chance to return wrongly
  (`tests/component/melder/aether/test_rift_component_gate_drains_before_teardown.py`, 0.2.8301)

Invariants/Guarantees:
- tier intent is explicitly documented in `tests/component/INFO.MD`: real core
  objects, stubbed external boundaries, deterministic, contract-level assertions
- 210 `test_*.py` modules among 212 `.py` files (recounted 2026-12-22 for 0.2.8347, which added the whole-Book check's
  module; it read 209 among 211, recounted 2026-12-22 for 0.2.8346, which added the cleaned-up
  spell's module and the resolution run's end module; it read 207 among 209, recounted 2026-12-20 for 0.2.8344, which
  added the late bind's
  RiskManager error module; it read 206 among 208, recounted 2026-12-19 for 0.2.8341, which added the plane's nested
  transactions module; it read 205 among 207, recounted 2026-12-19 for 0.2.8340, which added the frame doors'
  plane-claims module; it read 204 among 206, recounted 2026-12-17 for 0.2.8338, which added the DevOps
  commands' component module; the modules landed between 0.2.8325 and 0.2.8337 were not counted here; it read 189
  among 191, recounted 2026-12-06 for 0.2.8325, which added the two
  `ensure_bound` modules; 187 among 189 for 0.2.8324, which added the spell-ID collision module; 186 among 188 for
  0.2.8319-0.2.8322, which added two; it
  read 180 among 182 at 0.2.8301 with the Rift gate-drain module, and four modules landed between that recount and
  this pass uncounted; 179 among 181 at 0.2.8292, 178 among 180 before, and 177 among 179 before the Rift race
  module of 0.2.8289)

Failure Modes:
- component tests drift into unit-style internals or full integration sprawl

Observability:
- visible through component-slice regressions

Extension Points:
- new slice tests for cross-object seams

Key Files (C1):
- `tests/component/INFO.MD`
- No harness or support module of its own; the 107 test_*.py modules in
  tests/component/melder/aether/ (recounted 2026-12-22 for 0.2.8347, with the whole-Book check's module; 106
  recounted 2026-12-22 for 0.2.8346, with the cleaned-up spell's module; 105
  recounted 2026-12-19 for 0.2.8341, with the plane's nested transactions module;
  104 recounted 2026-12-19 for 0.2.8340, with the frame doors' plane-claims module; 103
  recounted 2026-12-17 for 0.2.8338, with the DevOps commands' component module; 90
  recounted 2026-12-06, with the two component modules of #354 and #351; 86 from
  2026-11-09, 85 before the Rift gate-drain module; 84 before the Rift
  agents-and-teardown module, 2026-11-08) depend only on the shared surfaces at tests/ and the scoped conftests
  named in `tests_architecture.md`; the module-local thread and lock stand-ins of the three Rift race modules are
  not shared. Paths in this bullet are written
  WITHOUT backticks because they are directories - descriptive, never citations.
- No harness or support module of its own; the 7 test_*.py modules in
  tests/component/melder/crystallizer/ depend only on the shared surfaces at tests/ and the scoped
  conftests named in `tests_architecture.md`. Paths in this bullet are written
  WITHOUT backticks because they are directories - descriptive, never citations.
- No harness or support module of its own; the 1 test_*.py modules in
  tests/component/melder/mutation_research/ depend only on the shared surfaces at tests/ and the scoped
  conftests named in `tests_architecture.md`. Paths in this bullet are written
  WITHOUT backticks because they are directories - descriptive, never citations.
- `tests/component/melder/spellbook/compiler_test_helpers.py`
- `tests/component/melder/spellbook/spell_compiler_runtime_test_support.py`
- The spellbook tree carries 91 `test_*.py` modules beneath these (recounted 2026-12-22; it read 84); they are the
  CONTENT of this component rather than its key surfaces, and are counted here
  rather than cited so the core set stays a set an agent can verify.
- No harness or support module of its own; the 4 test_*.py modules in
  tests/component/melder/utilities/ depend only on the shared surfaces at tests/ and the scoped
  conftests named in `tests_architecture.md`. Paths in this bullet are written
  WITHOUT backticks because they are directories - descriptive, never citations.

### Component: Integration Runtime Suite
Purpose:
- Validate real runtime wiring across Melder subsystems and AR surfaces.

Responsibilities:
- build real Spellbook/Conduit/Nexus/Rift stacks
- exercise descriptor projection and viewer matrices
- exercise room-mode harnesses and JSON-like request drivers
- cover additional integration lanes for conduit, crystallizer, live_sim,
  multithreading, mutation_research, and spellbook behavior

Protects:
- behaviour that only exists once several real subsystems are wired: meld through
  the real front door across linked and clustered conduits, scope ordering and
  existence across lineages and SpellSpaces, contracts and ownership transfer,
  disposal order at scoped teardown, Nexus projection after passive publication,
  and room behaviour driven through the Rift benches
- the concurrency claims the unit tier cannot make: link/contract churn under
  concurrent melds, the meld lock order (shapes that deadlocked before the
  per-slot build locks), and thread-safe lazy loading of the packaged documents
  (see `### Subcomponent: Multithreading Integration Cluster`)
- a whole application bootstrapped the way a user would, automatic and dynamic
  (see `### Subcomponent: Live Sim Integration Cluster`)
- managed pools through real worlds (0.2.8241-0.2.8246): pools in the owning root's store, leases across frames,
  binding names, notches, borrowers and lessers, the release registry, ownership transfers, a restored world and a
  settings change that keeps one spell and pool (0.2.8254) (see `### Subcomponent: Conduit Integration Cluster`)
- versions staged before conjure (0.2.8248): every family staged with `bind_inactive` before conjure melds after a
  notch as one staged after it (see `### Subcomponent: Spellbook Integration Cluster`)
- the public notch target (0.2.8249): the stage -> notch -> meld loop and its revert by version id in real worlds,
  and every foreign target refused with both indexes intact (see `### Subcomponent: Spellbook Integration Cluster`)
- contract consumers and dependents following a provider change (0.2.8250): a borrower's contract consumer
  follows its lender's notches with one rebuild each or fails as a first meld would, a lost provider is named
  with its remedy, a version grant comes back on a notch back, and dependents one and two hops from a notched
  spell, in its Book or across Books, build the new version (see
  `### Subcomponent: Conduit Integration Cluster`)
- the exact lookup by spell_id (0.2.8253): a parked version's spell_id answers that version on its lender and
  on a linked borrower, each version answers its own permissions and is granted and ungranted by its spell_id,
  and a transfer and a dependency grant keep resolving through the index (see
  `### Subcomponent: Spellbook Integration Cluster`); a capability room answers the active version by spell_id,
  source id and index and refuses a parked one (see `### Subcomponent: Aether Integration Cluster`)
- one binding per index through real worlds (0.2.8273): the suites stage every version at its index's binding,
  a move onto an index bound another way and a staging at another address are refused with nothing moved, and a
  graft's merge files a member bound another way as a shortfall (see
  `### Subcomponent: Spellbook Integration Cluster` and `### Subcomponent: Crystallizer Integration Cluster`)
- the creation-cache save against a rename Windows itself refuses while the bundle is held open (2026-10-24,
  tests only; Windows only, skipped elsewhere): a hold that ends within the save's retries, one that outlasts
  them, and a meld through a refused save (see `### Subcomponent: Conduit Integration Cluster`)
- one active spell per address (0.2.8279-0.2.8280): every same-frame path that registers or exposes a spell -
  bind, a second Book, a scan, a staging, a notch, an index move, a transfer, a borrower, an upgraded lesser, a
  graft - refuses a second spell at a held address, and transfers and links across frames are refused (see
  `### Subcomponent: Spellbook Integration Cluster` and `### Subcomponent: Crystallizer Integration Cluster`)
- class lookups hidden by a frame (0.2.8281): the probe matrix as whole-text regressions, the re-gate paths and
  five strict xfails on GitHub #210 (see `### Subcomponent: Spellbook Integration Cluster`)

Inputs:
- real runtime objects
- shared bench support

Outputs:
- end-to-end or near-end-to-end behavioral assertions

Owned State:
- harness-local runtime objects and manifests

Lifecycle/Cleanup:
- runtime-heavy files reset singleton surfaces and cleanup harness-owned
  objects explicitly

Concurrency/Threading:
- the multithreading directory drives real threads: orchestrated mutation lanes
  against concurrent meld workers, lock-order shapes run in child processes under
  gate timeouts with a `subprocess.run(timeout=...)` backstop, and sixteen-thread
  races on first lazy loads; the conduit concurrency file stresses
  concurrent melds across four linked conduits

Invariants/Guarantees:
- integration tests use real runtime stacks rather than hand-built shallow mocks
- 194 `test_*.py` modules among 201 `.py` files (recounted 2026-12-19 for 0.2.8340, with its load plane-claims module
  and 0.2.8335's `test_aether_integration_change_records.py` counted here for the first time; 192 among 199
  recounted 2026-12-06 for 0.2.8323; 189 among 196 on
  2026-11-08, three modules landed since uncounted); the others are benches and the live-sim application

Failure Modes:
- expensive or flaky runtime setup if singleton/reset discipline drifts
- a rare race shows as an intermittent multithreading failure; it is pinned by a
  deterministic stand-in at the unit tier, not by rerunning this suite

Observability:
- matrix and harness failures expose multi-object regressions

Extension Points:
- new room-mode benches
- new subsystem integration lanes

Key Files (C1):
- `tests/integration/melder/aether/rift/capability_rift_json_testbench_support.py`
- `tests/integration/melder/aether/rift/codegen_rift_json_testbench_support.py`
- `tests/integration/melder/aether/rift/static_rift_json_testbench_support.py`
- The aether tree carries 52 `test_*.py` modules beneath these; they are the
  CONTENT of this component rather than its key surfaces, and are counted here
  rather than cited so the core set stays a set an agent can verify.
- The rift tree (inside the aether tree) carries 4 `test_*.py` modules, three of them
  over the same three benches; they are counted here rather than cited.
- No harness or support module of its own; the 47 test_*.py modules in
  tests/integration/melder/conduit/ depend only on the shared surfaces at tests/ and the scoped
  conftests named in `tests_architecture.md`. Paths in this bullet are written
  WITHOUT backticks because they are directories - descriptive, never citations.
- No harness or support module of its own; the 23 test_*.py modules in
  tests/integration/melder/crystallizer/ depend only on the shared surfaces at tests/ and the scoped
  conftests named in `tests_architecture.md`. Paths in this bullet are written
  WITHOUT backticks because they are directories - descriptive, never citations.
- `tests/integration/melder/live_sim/bootstrap.py`
- `tests/integration/melder/live_sim/conftest.py`
- `tests/integration/melder/live_sim/interfaces/protocols.py`
- `tests/integration/melder/live_sim/mini_application/application.py`
- The live_sim tree carries 2 `test_*.py` modules beneath these; they are the
  CONTENT of this component rather than its key surfaces, and are counted here
  rather than cited so the core set stays a set an agent can verify.
- No harness or support module of its own; the 6 test_*.py modules in
  tests/integration/melder/multithreading/ depend only on the shared surfaces at tests/ and the scoped
  conftests named in `tests_architecture.md`. Paths in this bullet are written
  WITHOUT backticks because they are directories - descriptive, never citations.
- No harness or support module of its own; the 3 test_*.py modules in
  tests/integration/melder/mutation_research/ depend only on the shared surfaces at tests/ and the scoped
  conftests named in `tests_architecture.md`. Paths in this bullet are written
  WITHOUT backticks because they are directories - descriptive, never citations.
- No harness or support module of its own; the 56 test_*.py modules in
  tests/integration/melder/spellbook/ depend only on the shared surfaces at tests/ and the scoped
  conftests named in `tests_architecture.md`. Paths in this bullet are written
  WITHOUT backticks because they are directories - descriptive, never citations.

### Component: Mock Fixture Corpus
Purpose:
- Provide deterministic helper modules, classes, scan-bind fixtures, and
  crystallizer harness surfaces for tests that should not depend on ad hoc
  inline mock object definitions.

Responsibilities:
- host spellbook-oriented helper classes/modules
- host crystallizer fixture packages and synthetic-module harnesses
- support scan/bind import and duplicate/reexport cases

Protects:
- scan-bind refusals and edge cases against modules of fixed shape (corrupt
  `scan_bind` metadata, duplicates, an empty module, lambdas, re-exports, wrapped
  callables)
- crystallizer module-graph extraction against one fixed physical package
  (`spell_crystal_demo_pkg`), which `spell_crystal_harness.py` imports under a known
  prefix so the expected targets, dependencies and kinds are stable

Inputs:
- imported by unit/component/integration tests

Outputs:
- stable fake modules, helper classes, and crystallizer test harness packages

Owned State:
- static fixture modules only

Lifecycle/Cleanup:
- normal Python module import lifecycle

Concurrency/Threading:
- no dedicated threading behavior

Invariants/Guarantees:
- mocks are repo-local and deterministic

Failure Modes:
- drift between fixture modules and the import/use cases they support

Observability:
- scan/bind and spellbook tests fail when mock modules drift

Extension Points:
- new deterministic fixture modules for new scan/bind or spellbook cases

Key Files (C1):
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/__init__.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/api/__init__.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/api/feature.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/api/surface.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/branch/__init__.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/branch/aggregate.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/branch/leaf_a.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/branch/leaf_b.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/deep/__init__.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/deep/level1/__init__.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/deep/level1/level2/__init__.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/deep/level1/level2/provider.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/deep/level1/provider.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/nested/__init__.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/nested/provider.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/nested/reexport.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/root.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_api_feature.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_api_surface.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_branch.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_deep.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_duplicate.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_multibranch.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_package_import.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_reexport.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_with_synthetic.py`
- `tests/mocks/crystallizer/spell_crystal_demo_pkg/shared.py`
- `tests/mocks/crystallizer/spell_crystal_harness.py`
- `tests/mocks/crystallizer/synthetic_module_harness.py`
- `tests/mocks/spellbook/contract_classes.py`
- `tests/mocks/spellbook/core_classes.py`
- `tests/mocks/spellbook/deep_layers.py`
- `tests/mocks/spellbook/factories.py`
- `tests/mocks/spellbook/protocols.py`
- `tests/mocks/spellbook/scan_bind_module_bad_metadata.py`
- `tests/mocks/spellbook/scan_bind_module_core.py`
- `tests/mocks/spellbook/scan_bind_module_duplicate.py`
- `tests/mocks/spellbook/scan_bind_module_empty.py`
- `tests/mocks/spellbook/scan_bind_module_lambda.py`
- `tests/mocks/spellbook/scan_bind_module_lambda_invalid.py`
- `tests/mocks/spellbook/scan_bind_module_reexport.py`
- `tests/mocks/spellbook/scan_bind_module_wrapped.py`

### Component: Experimentation And Profiling Trees (Local Only)
Purpose:
- Hold the experiments, probes and benches that informed design decisions, plus
  opt-in profiling scripts, outside the three tiers CI runs.

Responsibilities:
- `tests/experimentation/`: 33 `test_*.py` experiment and probe modules (cache and
  meld parity probes, lineage and SpellSpace experiments, performance
  comparisons) and bench modules; a local `pytest` collects the test modules
- supply the two synthetic-module benches that component and integration
  crystallizer tests import as stable cases (see
  `### Subcomponent: Synthetic Module Experiment Benches`)
- `tests/experiments/cprofile_testing/`: crystallizer and mutation-research
  profiling scripts; their `pytest_profile_*.py` wrappers are named to avoid
  default discovery and run only when passed explicitly

Protects:
- nothing CI enforces. The probes record measured answers to design questions; a
  probe that starts failing means the question's answer changed, which is worth
  reading but is not a regression gate

Inputs:
- the local runtime; for the profiling scripts, a size argument such as `small`

Outputs:
- pytest results locally; profiling timings and `.prof`/`.txt` files under
  `results/`, ignored by that directory's own `.gitignore`

Owned State:
- case packages the synthetic-module benches write under their own directory
  (see `## Unknowns` for the tracked copies)

Lifecycle/Cleanup:
- the benches remove their case directories in teardown with
  `shutil.rmtree(..., ignore_errors=True)`, so a removal that fails leaves the
  directory behind without a signal; a new case always gets a fresh directory name

Concurrency/Threading:
- several experiments measure thread behavior (cross-thread SpellSpace scope,
  atomic counters); none is a gate

Invariants/Guarantees:
- not in CI: the driver runs only the three tiers, and `tests/experiments/` holds
  no module matching default discovery
- 196 `.py` files in `tests/experimentation/`, 140 of them generated case packages

Failure Modes:
- a probe written for older behavior fails after a deliberate change; update or
  retire the probe rather than the runtime

Observability:
- local pytest output; profiling scripts print their timings

Extension Points:
- new probe modules; new profiling tiers in the profiling harness

Key Files (C1):
- `tests/experimentation/unittest_synthetic_module_edge_cases_testbench.py`
- `tests/experimentation/physical_to_synthetic_module_swap_semantics_testbench.py`
- `tests/experiments/cprofile_testing/profile_harness.py`
- The 33 `test_*.py` modules in tests/experimentation/ are counted here rather than
  cited; they are this component's content.

### Component: Native Enum and Cached Terminal State Contracts
- Purpose: detect terminal-name drift at native lookup, recording and public cached-load boundaries.
- Responsibilities: pin enum names, order, current values and historical inputs, case variants, family
  refusal and old/new persisted intent without replacing replay logic.
- Inputs: real native enums and hosted Nexus/MR lifecycle emissions; isolated JSON caches with only
  the terminal spelling adapted for legacy input.
- Outputs: member identity/value and canonical capture assertions; public load reports with zero
  rebuilt cleaned roots and exact shortfalls, or correctly rebuilt live-state controls.
- Owned State: test-local enum types and helper cache entries; one runtime world and pytest
  temporary cache directory per integration case.
- Lifecycle/Cleanup: focused cases clear the helper cache before and after. Integration fixtures use
  normal Aether reset/reboot and rebind Spellbook/Conduit references before and after each case.
- Concurrency/Threading: fixtures select the real sequential and two-worker parallel drivers;
  `report["plan"]` proves which ran. No private replay or mocked admission/restore logic.
- Invariants/Guarantees: one terminal Python name, exact StrEnum values and old-input readers; declared-name and
  alias lookup keeps lowercase-key precedence. Foreign StrEnum refuses cold and after equal-string
  warming for positional/keyword calls. Real chronology is enabled, disabled, CLEANED; both terminal
  spellings suppress rebuilding. Live controls rebuild configuration and MR organization; unsupported
  old/new majors refuse. `SpellValidity` and `ConduitState` take every old ordinal, int or float, and its
  captured pickle; `RecordedUnitState` reads the old "cleaned" and its pickle while CLEANED's value is "CLEANED"
  (`test_cleaned_strenum_657.py`, 3 tests, 5 cases, catalogued 2026-11-08).
- Failure Modes: lowercase-only reader guards reconstructed both canonical roots; unchanged public
  built-count assertions detect this. Missing temporary I/O is a setup error, never a product pass.
- Observability: pytest results and real profile/cache/load payloads; no whole-suite coverage or
  hosted CI result is claimed.
- Extension Points: extend the matrix for new enum or recorded lifecycle names while retaining real
  admission, public cache I/O and normal world teardown.
- Key Files (C1):
  - `tests/unit/melder/utilities/helpers/test_general_helpers.py`
  - `tests/unit/melder/test_cleaned_enum_contracts_656.py`
  - `tests/integration/melder/crystallizer/test_cleaned_record_names_656.py`
  - `tests/unit/melder/test_cleaned_strenum_657.py`


### Component: String Enum Compatibility and Persistence Tests
- Purpose: detect incompatible enum value, family and record changes across the selected native boundaries.
- Responsibilities: test historical pickle inputs, exact canonical values and unchanged outputs; exercise
  native enum helper family checks, actual cached Nexus and research replay, and scope claim collision.
- Inputs: actual enum members, fixed pre-change protocol-4 payloads, plain legacy strings and real
  Nexus/MutationResearch checkpoints, plus the real frame-create strategy and claim table.
- Outputs: member identity and value assertions, plain record/JSON checks, stable diagnostic snapshots,
  and a rejected conflicting claim before the held world scope is released.
- Owned State: test-local enum examples and isolated pytest temporary caches; integration fixtures own
  their Aether world and reboot it through the existing support fixtures.
- Lifecycle/Cleanup: the claim test cleans its table; hosted integration tests reset their world and
  use public checkpoint/cache lifecycle paths rather than replacing the restore engine. The SystemState
  recorder fixture (catalogued 2026-11-08) resets four roots after its test without booting a new Aether - a
  SINGLETON VOID by `tests_architecture`'s definition; the socket-cache module boots a fresh world for each of
  its two worlds and points the system cache root at `tmp_path`.
- Concurrency/Threading: the selected claim test exercises real sequential contention; existing
  mediator tests cover threaded exclusion. The result does not assert whole-suite concurrency coverage.
- Invariants/Guarantees: captured old protocol-4 pickles load and selected values match member names.
  Scope keys, participant/aetheric-session output, admission descriptions and claim wire tokens retain
  their tested projections; SocketKind rows remain numeric. Real bind/link tests cover legacy, canonical
  and member forms; a DevOps session returns its stored enum directly, which now renders uppercase.
  Managed-mode and state-flag tests prevent foreign families from impersonating typed inputs.
  Until 0.2.8328 a real mediator commit with BIND.value had to abort on structural failure, and until 0.2.8334 raw
  NOTCH preserved the old raw-string path while the enum NOTCH kept its compiled-member shortcut. Since 0.2.8334 (C15
  of GitHub #209) `test_devops_transaction_type_strenum_657.py` pins that the structural gate runs no phases for any
  spelling of BIND or NOTCH (8 cases) and that a BIND commit, in every spelling, commits without them (3 cases).
  Since 2026-11-08 the catalogue holds thirteen more modules of the 0.2.8277 conversion (46 tests, 132 cases by
  collection): ContractTypes, DetailReason, Permissions, Policies, IncidentSeverity, IncidentStatus,
  SpellStateChangeReason, TargetSpecKind, SpellBindingKind, ParameterDIShape, SystemDiagnosticSeverity, SpellType
  and SystemState take each old ordinal, int or float, and its protocol-4 pickle and refuse values outside them;
  the mediator's TransactionType and the DevOps ClaimMode read their old lowercase and x/s/ix tokens, and
  descriptions, fact families, activity filters, request scope claims and blocking evidence keep those tokens.
  Typed consumers refuse an equal string or a foreign StrEnum: contract details (TypeError), the incident status
  filter, the enum helper in either cache order, DI-shape dispatch (the requirements iterator, Phase 3's
  dependency key, the parameter policy, the annotation guard) and the frame posture (ValueError). A real
  recorder sees the frame's state as a plain "dynamic" before JSON and rebuilds the frozen posture from the
  checkpoint; a cache-hit world replays an unresolved socket - the refusal and the override - without rerunning
  the conduit plan phases or rewriting the bundle.
- Failure Modes: mismatched values, equal foreign legacy members, foreign configuration/research
  families or a split world key cause targeted failures. A temporary-directory setup error is not a pass.
- Observability: pytest reports and public cached record/load results. The combined selected run is
  832 passed on its recorded source cut, without claiming repository-wide coverage or hosted CI. The
  thirteen modules catalogued 2026-11-08 are mapped from their source; no run of them is claimed.
- Extension Points: extend fixtures with actual old payloads and real behavior when another enum or
  persistence contract changes; do not infer unknown external serializers from this test surface.
- Key Files (C1):
  - `tests/unit/melder/aether/test_nexus_rift_enum_strings_657.py`
  - `tests/unit/melder/aether/test_nexus_configuration_enums_657.py`
  - `tests/integration/melder/crystallizer/test_nexus_config_enum_persistence_657.py`
  - `tests/integration/melder/crystallizer/test_crystallizer_restore_integration.py`
  - `tests/integration/melder/crystallizer/test_restore_spellframe_kind_integration.py`
  - `tests/unit/melder/spellbook/spellframe_kind/test_spellframe_kind_strenum_657.py`
  - `tests/unit/melder/mutation_research/research_set/test_research_enum_strings_657.py`
  - `tests/unit/melder/aether/aetheric_mediator/test_participation_enum_strings_657.py`
  - `tests/unit/melder/aether/aetheric_mediator/test_session_enum_strings_657.py`
  - `tests/unit/melder/aether/aetheric_mediator/test_scope_prefix_strings_657.py`
  - `tests/unit/melder/aether/aetheric_mediator/test_admission_reason_strings_657.py`
  - `tests/unit/melder/aether/aetheric_mediator/test_aetheric_mediator_unit.py`
  - `tests/component/melder/aether/conduit/test_transaction_type_compatibility_657.py`
  - `tests/unit/melder/spellbook/spell_compiler/test_socket_kind_strenum_657.py`
  - `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_state_strenum_657.py`
  - `tests/unit/melder/spellbook/bind/test_lifetime_enums_strenum_657.py`
  - `tests/unit/melder/aether/dev_ops/change_control_manager/test_devops_transaction_type_strenum_657.py`
  - `tests/unit/melder/aether/aetheric_mediator/test_claim_mode_strenum_657.py`
  - `tests/unit/melder/aether/aetheric_mediator/test_transaction_type_strenum_657.py`
  - `tests/unit/melder/aether/conduit/conduit_ward/contract/test_contract_enums_strenum_657.py`
  - `tests/unit/melder/aether/conduit/conduit_ward/test_permission_policy_strenum_657.py`
  - `tests/unit/melder/aether/dev_ops/change_control_manager/test_devops_claim_mode_strenum_657.py`
  - `tests/unit/melder/aether/dev_ops/incident_manager/test_incident_enums_strenum_657.py`
  - `tests/unit/melder/aether/dev_ops/spell_system_states/test_change_reason_strenum_657.py`
  - `tests/unit/melder/spellbook/spell_crafter/dag/test_target_kind_strenum_657.py`
  - `tests/unit/melder/spellbook/spell_crafter/spell_examiner/profiles/test_binding_kind_strenum_657.py`
  - `tests/unit/melder/spellbook/spell_crafter/spell_examiner/spell_requirements_finder/test_parameter_di_shape_strenum_657.py`
  - `tests/unit/melder/spellbook/spell_crafter/system/test_diagnostic_severity_strenum_657.py`
  - `tests/unit/melder/spellbook/test_spell_type_strenum_657.py`
  - `tests/integration/melder/crystallizer/test_system_state_strenum_657.py`
  - `tests/integration/melder/spellbook/test_socket_cache_strenum_657.py`

## C2 Subcomponents Catalog

### Subcomponent: `conftest.py` Path Bootstrap
Parent Component: Pytest Runner And Path Bootstrap
Purpose:
- prepend `src/` to `sys.path` for test execution
Contract/Interface:
- project-root and `src/` path insertion
Key Files (C1):
- `tests/conftest.py`

### Subcomponent: Frame Posture Test Support
Parent Component: Shared Test Support And Matrix Fixtures
Purpose:
- centralize automatic/dynamic frame-posture configuration helpers reused
  across runtime-heavy test lanes
Contract/Interface:
- applies default frame posture to `SpellbookConfiguration` objects for test
  setup without duplicating posture boilerplate in each test file
Key Files (C1):
- `tests/_frame_posture_test_support.py`

### Subcomponent: Nexus Viewer Matrix Support
Parent Component: Shared Test Support And Matrix Fixtures
Purpose:
- build descriptor, compiled ACL surface, and `FrameViewer` fixtures
Contract/Interface:
- `build_descriptor`, `build_surface`, `build_viewer`,
  `build_multi_frame_viewer`
- `ViewerProjectionRiftDouble` owns one open `RiftGate` and exposes it as `rift_gate`, as a live Rift does, because
  every viewer read takes the calling thread's ticket on it (0.2.8301, GitHub #274, step 3); the detached Rift
  doubles of `test_nexus.py`, `test_rift_space.py` and `test_static_rift_space.py` gained the same gate
Key Files (C1):
- `tests/_nexus_viewer_matrix_support.py`

### Subcomponent: Annotation Integrity Audit Support
Parent Component: Shared Test Support And Matrix Fixtures
Purpose:
- locate annotations in a source tree that raise when Python 3.14 evaluates them: a string literal
  used as a `|` operand (`"Conduit" | None`) or a name no scope binds, even under `TYPE_CHECKING`
  (added 2026-09-26)
Contract/Interface:
- `AnnotationAudit(src_root, package, static=..., dynamic=...).run().findings()` returns
  `AnnotationFinding` rows (`kind`, `path`, `line`, `owner`, `detail`); kinds `STRING_IN_UNION`,
  `UNDEFINED_NAME`, `UNPARSEABLE_STRING`, `EVAL_ERROR`, plus `IMPORT_ERROR` / `TC_IMPORT_ERROR` when a
  module or one of its `TYPE_CHECKING` imports cannot be loaded
- `StaticAnnotationAudit` parses source only; `DynamicAnnotationAudit` imports every module, binds
  its own `TYPE_CHECKING` imports and evaluates every annotation owner in VALUE format, so it mutates
  module globals and runs in a separate process through the command-line entry point
- guard: `tests/unit/melder/test_annotation_integrity.py` asserts zero static and dynamic findings
  for `src/melder`, checks both passes against a seeded control package, and pins the string-union
  shapes that raise on every observed 3.14 build (a `typing.Union` operand is build-dependent: it
  raised on 3.14.0rc2 and wraps the string in a ForwardRef on 3.14.7)
Key Files (C1):
- `tests/_annotation_audit_support.py`
- `tests/unit/melder/test_annotation_integrity.py`

### Subcomponent: Static Rift JSON Bench
Parent Component: Shared Test Support And Matrix Fixtures
Purpose:
- build a real static-room harness with JSON-like request and turn-script
  dispatch
Contract/Interface:
- `StaticRiftJsonBench`
- manifest/object/turn placeholder resolution
Key Files (C1):
- `tests/integration/melder/aether/rift/static_rift_json_testbench_support.py`
- `tests/integration/melder/aether/rift/test_static_rift_json_testbench_integration.py`

### Subcomponent: Capability Rift JSON Bench
Parent Component: Shared Test Support And Matrix Fixtures
Purpose:
- build a real capability-room harness with JSON-like request and turn-script
  dispatch
Contract/Interface:
- `CapabilityRiftJsonBench`
- manifest and saved-turn placeholder resolution
Key Files (C1):
- `tests/integration/melder/aether/rift/capability_rift_json_testbench_support.py`
- `tests/integration/melder/aether/rift/test_capability_rift_json_testbench_integration.py`

### Subcomponent: Synthetic Module Experiment Benches
Parent Component: Shared Test Support And Matrix Fixtures
Purpose:
- provide reusable synthetic-module and importlib scenario runners consumed by
  crystallizer component/integration tests
Contract/Interface:
- stable experiment functions wrapped as component/integration cases instead of
  re-encoding synthetic graphs inside the test files
Key Files (C1):
- `tests/experimentation/unittest_synthetic_module_edge_cases_testbench.py`
- `tests/experimentation/physical_to_synthetic_module_swap_semantics_testbench.py`

### Subcomponent: Compiler And Codegen Test Helpers
Parent Component: Shared Test Support And Matrix Fixtures
Purpose:
- provide reusable doubles and phase-runner helpers for codegen-system and
  spell compiler test lanes
Contract/Interface:
- namespace/event/memory doubles for codegen tests plus helper functions that
  drive compiler phases through the supported compiler-system surfaces
- `whole_book_run(spell, conduit_id)` runs phase 5 for the spell's whole Book and keeps the run open for its block: the
  `WholeBookRun` it yields reads the run's index and root blueprints and runs phases 6 and 7 over them; leaving the
  block ends the run as conjure does, each spell keeping its own blueprint (0.2.8346, GitHub #384)
- `DetachedRiftProjectionOwner`, the Rift double, carries a frozen default `RiftConfiguration` as a live Rift does,
  because the namespace builder reads the room's output-capture settings from it (GitHub #337, 2026-11-21)
Key Files (C1):
- `tests/_codegen_system_support.py`
- `tests/component/melder/spellbook/compiler_test_helpers.py`
- `tests/component/melder/spellbook/spell_compiler_runtime_test_support.py`

### Subcomponent: Cleanup Recheck Handshake Support
Parent Component: Shared Test Support And Matrix Fixtures
Purpose:
- run the two `cleanup()` callers of a two-caller `*_cleanup_rechecks_cleaned_inside_lock` test in a fixed
  order, so the second has passed the object's outer `_cleaned` check and is about to block on its lock while
  the first still holds it (added 2026-11-08; GitHub #269, the first outcome group of #206)
Contract/Interface:
- `CleanupRecheckLock`, installed as the object's `_lock`: the first thread to enter is the holder - it takes
  the real `RLock`, sets `holder_entered`, waits for `contender_waiting`, runs `on_holder_ready` when one was
  given and only then returns from `__enter__`; any other thread is the contender and sets `contender_waiting`
  before it blocks; the recorded holder re-enters without signalling. A failed entry (no contender within
  `WAIT_SECONDS`, 10 s, or a raising `on_holder_ready`) releases the real lock before the error leaves
  `__enter__`. The role is decided under a leaf `_state_lock`
- `CleanupRecheckHandshake(on_holder_ready=None)`: install `lock`, then `run(cleanup)` starts the holder thread,
  polls until `holder_entered` is set (failing early when the holder ends without entering), starts the
  contender, joins both within `JOIN_SECONDS` (10 s) and raises one AssertionError naming what went wrong - a
  caller still alive, or the callers' errors, which `_call` keeps from the thread hook, chained from the first.
  Both threads are daemons. The waits only bound a broken run; the events give the order. What the object
  reads afterwards is the test's to assert
Protects:
- the inner recheck in 32 tests in 30 unit files, each of which installed a hand-made `_CoordinatedLock` until
  2026-11-08 - 15 files (17 tests) in tests/unit/melder/aether/: the frame ACL builder, profile builder,
  container, manager, compiled access surface and configuration chain, the codegen and view configurations,
  the codegen and command profiles, the ruleset, profile and view profile of `test_frame_acl_profile.py`, the
  frame descriptor manager, the FrameLink contract and the Nexus and Rift configurations; 10 in its dev_ops/
  subtree: the change-control conflict, embargo, orchestrator and transaction managers, the incident and its
  manager, the risk manager, the conduit-resolution and spell-system states and the DevOps manager; and 5 in
  tests/unit/melder/spellbook/spell_crafter/: the spell requirements, parameter requirements and requirements
  finder, the symbolic dependency and the symbolic graph. The directories are descriptive, never citations
- since GitHub #271 (0.2.8288) two more tests use it, neither ever hand-made: the concurrent-cleanup tests of
  the FrameLink contract and of the FrameLink runtime contract, so 34 tests in 31 files, 16 files (19 tests) in
  tests/unit/melder/aether/ (recounted 2026-11-08 from the `CleanupRecheckHandshake(` call sites)
- three of the tests pass `on_holder_ready` to mark the object cleaned while the holder holds the lock and the
  contender waits (the FrameLink contract, the command profile, the spell parameter requirements); the other
  31 (29 until GitHub #271) let the holder clean for real, so the contender meets the flag the real cleanup set
- what the hand-made lock lost: it read its first-caller event before acquiring, so two callers could both
  read it unset; nobody announced the second, the first caller's one-second wait failed inside `__enter__`
  with the lock held, and the other thread blocked on it for good (the macOS 3.14.1t CI failure of GitHub #206)
- not its concern: the single-threaded stand-ins - locks that set `_cleaned` on entry, and the FrameLink runtime
  contract's synchronous `_CoordinatedLock` (see `### Flow: FrameLink Cleanup Guard Stand-In`) - which have no
  handshake to lose; nor, since GitHub #271, the FrameLink contract file's `_LockReadHook` and
  `_CleanupBeforeAcquireLock` (see `### Flow: FrameLink Lifecycle Race Stand-Ins`; it read "the FrameLink files'")
Key Files (C1):
- `tests/_cleanup_recheck_support.py`

### Subcomponent: Aether/Nexus/Rift Unit Cluster
Parent Component: Unit Test Suite
Purpose:
- cover AR-facing runtime contracts, descriptors, ACLs, room surfaces, and
  related manager classes
- cover the frame and store primitives the aether tree's lanes pin beside them: the conduit cloud's admission,
  the lookup container's address claim and a Creations store's slots by binding (0.2.8274)
Protects:
- FrameLink cleanup's inside-lock guard (`test_frame_link_runtime_contracts.py`): a real cleanup
  completes before the outer lock acquisition, so the outer call must return without touching
  retired fields; metadata then refuses access and another cleanup returns normally. The stand-in
  uses no worker threads or scheduling deadline (see `### Flow: FrameLink Cleanup Guard Stand-In`)
- the FrameLink lifecycle races of GitHub #271 (0.2.8288), in `test_frame_link_contract_profiles.py` (11 tests,
  25 cases) and `test_frame_link_runtime_contracts.py` (9 tests, 15 cases since the owner's decision of
  2026-11-08 removed its D1 test; it read 10 tests, 16 cases): a real cleanup clears the contract's selection
  and metadata maps - held from before, so cleared, not dropped - and deletes its five owned fields, and the
  link's cleanup deletes `_link_id` and, by that decision, `_lock` with the rest; every public read of a cleaned
  contract (eight) or link (seven) raises the documented RuntimeError; two concurrent cleanups driven by
  `CleanupRecheckHandshake` without `on_holder_ready` tear the object down once - the holder runs the real
  teardown, the contender returns at the in-lock recheck - and a third call returns; D1, the contract only since
  that decision (it read "D1:"): a cleanup past its outer `_cleaned` check while another cleanup runs to
  completion returns, where it raised AttributeError on a deleted `_lock`, because the contract's cleanup keeps
  `_lock` as a tombstone - FrameLinkContract is the documented exception, and a FrameLink cleanup that loads
  `_lock` after another one finished raises AttributeError by design; D2, the contract only: each of its four
  lock-guarded reads - `get_selected_contract_names`, `get_selected_contract_name`, `describe`, `clone` -
  overtaken by a cleanup before its lock load or while it waits on the lock raises the RuntimeError, not
  AttributeError, because it checks `_cleaned` again under the lock (4 reads by 2 windows)
- the single-thread stand-ins of those races (see `### Flow: FrameLink Lifecycle Race Stand-Ins`):
  `_LockReadHook`, a data descriptor installed as `_lock` on a per-test `__slots__` subclass, runs one armed
  callback - a complete cleanup - inside the caller's next `_lock` read, before the slot is read, and disarms
  first so the nested cleanup reads the slot plainly; `_CleanupBeforeAcquireLock`, in the contract file, runs a
  complete cleanup at its first entry and then acquires its real `RLock`. Both live in the contract file only
  since 2026-11-08: the link file's copy of `_LockReadHook` went with its D1 test (this bullet read "Each file
  carries its own `_LockReadHook`, typed for its own class's slot; the two copies are otherwise identical, and
  neither file says why they are not shared")
- cluster admission callback progress (0.2.8265): a second thread can read Cloud during member recording
  and during sharing; a failed registration before publication propagates its error and permits retry
- Nexus singleton and cold-start rules (a Nexus needs an Aether and publishes no
  singleton before one), Rift creation gated on an enabled Nexus and creation
  permission, projection refresh through the Rift gate barrier
- Rift constructor and frame-link guardrails, one primary space, idempotent cleanup
  that re-checks the cleaned flag under its lock; workstation binding and target
  guardrails; command-system lookups (conduit ids resolve through Aether's live lookup and a
  missing runtime frame keeps its frame error), and one room memory per top-level public call
- the value snapshot the four root configurations expose (`get_configuration_dictionary()`, 0.2.8212): exact
  properties, independence, equality, lifecycle states and the cleaned refusal
- the Aether reload lane carrying the spell-id regime (0.2.8213): a recorded per-frame regime reloads frozen,
  an absent one keeps the default and is reported missing
- the configuration read accessors (0.2.8208): `SpellbookConfiguration.aether_frame` ("default" when omitted,
  a named frame round-trips) and `frozen` (False until `freeze()` or `finalize()`), the posture's `frozen`
  (its builders refuse once it reads True), reads that change nothing, and the cleaned refusal
- the static rooms treating a managed spell like `many` (0.2.8243): static access names the existence instead
  of probing a store, the status payload says why, and a live pool never makes it a live static spell
- the Rift rooms' lookups by spell_id (0.2.8253; `test_command_system_spell_id_lookups.py`, 12 tests): over
  doubles that publish an index's active version and a parked one, the capability room's
  `get_spell_by_source_id` and `get_spell_by_spell_id` answer the version named through the owner Book's
  lookup, never the index's active one, refuse an ownerless record and a spell_id the owner Book no longer
  holds with messages naming the source id, and still check the spell-index ACL first; the static room melds
  only the named version for a spell_id or a source id and names what was asked when it refuses (not live,
  unsupported existence), while its index path still answers the first record of the index with a live
  object; both rooms advertise `get_spell_by_spell_id` and keep no `get_spell_by_id`
- the codegen presets' file posture (0.2.8270, D-10): the compiled deny list carries `open` for safe (the default
  profile), hybrid and every chain with the precision overlay, and not for permissive or full_access, and
  `pathlib` is an allowed import root of the permissive list only
  (`test_frame_acl_codegen_validation_profiles.py`); the engine's no-projection default denies `__import__` plus
  exactly the safe tuple, imports off (`test_codegen_system_unit_matrix.py`); and runtime builtins built from
  the safe tuple carry no `open` (`test_codegen_namespace_runtime_unit_matrix.py`)
- the address claim's compare-and-set (0.2.8273; `test_lookup_container_repoint.py`, 4 tests): `repoint` claims
  a free address for the incoming spell whatever spell was expected, moves one the expected spell holds - the
  reverse map with it - refuses one any other spell holds, returning the holder and leaving both maps as they
  were, and repointing an address to its holder changes nothing; a notch moves its index's address this way
- a store's slots by binding (0.2.8274; `test_creations_store_slots.py`, 11 tests, 13 cases, a bare store and
  spell stand-ins): every writer - both `add_creation` branches, `register_slot`, `register_many` and
  `add_many_creations` - files its key on its spell_id's shelf once, in first-filing order, with its shape; the
  count adds a `many` slot's length and one for any other slot holding a value; a whole purge retires every slot
  of the spell, newest-filed first, each with its own disposal record, and reads each slot's recorded shape
  whatever existence asks; a single purge finds its object in any slot of the spell; extract returns every slot
  with its key and restore files each row under it, the target's shelf dropped undisposed first; a row with no
  key restores under the bare spell_id, and a key without ':' is its own shelf; the shelves outlive `clear_all`
  and the pool reset and go with cleanup; eight threads filing keys at once leave each key on its shelf once
- a slot given back undisposed (0.2.8316-0.2.8327, #330): `test_creations_forget_slot.py` is removed with
  `Creations.forget_slot` at 0.2.8328 (#362)
- `Nexus.remove_rift`'s order (`test_nexus_orchestration_and_lifecycle.py`, 18 tests, catalogued 2026-11-08 for its
  `test_nexus_remove_rift_decrements_ref_counts_before_frame_cleanup`, changed for 0.2.8291; the other 17 were not
  read by that pass): over a fake Rift whose `_mark_cleaned_for_removal` records the mark and hands back two frames
  holding one count each, the gate is unregistered, the Rift marked, the orphaned Nexus-managed frame removed with
  both counts already gone and the Rift not yet torn down, and `_clean_owned_state` runs last; the Rift leaves both
  registries. The fake had `list_assigned_frame_names` and `cleanup` before GitHub #274's R4 residual fix, and the
  expected order gained the mark. Since 0.2.8301 the fake answers `check_cleaned` (`remove_rift` refuses a Rift
  cleaned outside Nexus before it drains or pops anything) and the fake gate controller hands back a gate whose
  `close_and_wait_until_free` records the drain, which the expected order now starts with
- the Rift gate's ticket model (GitHub #274, step 3, 0.2.8301; `test_rift_gate_thread_tickets.py`, 5 tests): a
  thread holding a ticket passes `admit_ticket` again at once while the gate is disabled (`close()`) and while
  another thread's `close_and_wait_until_free` has closed it, where a thread without a ticket is refused; a thread
  admitted twice counts as one ticket; a thread holding a ticket drains the gate without waiting for itself; a
  release after cleanup is a no-op. Each re-entry runs on a daemon thread joined within `_Bound.PROMPT_SECONDS`
  (`_Worker`), and every admission is paired with one release, as `CommandSystem` pairs them
- `RiftGate` and `RiftGateController` (`test_rift_gate.py`, 12 tests, catalogued 2026-11-09): the gate's open,
  wait, admit and entry-mode contracts, idempotent cleanup, and the controller's registry, counts, fan-out and
  entry modes. Changed for 0.2.8301: the counts are of threads inside (a nested registration on one thread counts
  once, so the controller totals 2 where they read 3), and the drain tests hold their ticket on another thread,
  since a drain never waits for the caller's own - the timeout test expects `RiftGateDrainTimeoutError`, still a
  RuntimeError with the old message, with `threads_inside` 1
- codegen validation's binding forms (GitHub #337, 0.2.8311), in `test_codegen_validation_strategy_unit_matrix.py`:
  name resolution accepts a load of a name bound by `except ... as` (also inside a function and with `except*`), each
  match capture (`case n`, `int() as n`, `[first, *rest]`, `{**rest}`) and PEP 695 type parameters (`TypeVar`,
  `ParamSpec`, `TypeVarTuple`, a generic class) - 11 cases, failing first on 0.2.8310 - and still refuses, with the
  exact message, a name nothing binds beside them, wildcards (`case _`, `[*_]`) included (5 cases)
- room code's captured output (GitHub #337, 0.2.8312): `test_codegen_output_capture_unit.py` (13 tests, 19 cases) pins
  `CodegenOutputCapture` - the builtin's `sep`/`end`/None semantics and TypeError text, an explicit `file` written
  through, the limit's exact boundary and truncation line, every later print counted, a refused limit (0, -1, bool,
  float), 8 threads x 200 prints losing nothing with the GIL off, idempotent cleanup - plus
  `CodegenExecutionResult.output` and its payload key and `CodegenNamespace.get_output` and its cleanup cascade;
  `test_rift_configuration.py` adds the room settings: defaults (capture on, 65,536), the chained setters, a limit
  refused when 0, negative, a bool, a string or a float, a non-bool switch refused, both refused once frozen.
  `test_nexus.py`'s detached Rift double carries a frozen default `RiftConfiguration`, as a live Rift does
- the room command line's reading rules (GitHub #339, 0.2.8314): `test_command_catalog_unit.py` (24 tests, 69
  cases) pins `CommandCatalog` on stand-in commands - the signature text as the source spells it, and a typing-only
  annotation read without being evaluated; the summary; the description, the text before `Args:`, before the first
  `Returns:`, `Raises:` or `Yields:`, or the whole docstring without one (4 cases); a command with no docstring; the
  `Args:` entries in their three forms and for `*args` and `**kwargs`; a property described by its entry, else its
  annotation text; the argument rows; the bind check's missing and unknown names (6 cases), `**kwargs` taking unknown
  names, `*args` never missing, and a positional-only parameter given by name both unknown and missing; the
  TypeError for arguments that are not a mapping with string keys (3 cases); both refusals and their messages (1 and
  4 cases); the summary row, the help and the tool definition's exact keys; and every JSON Schema mapping row (33
  cases), with `required` and `additionalProperties`
- where room code failed (GitHub #339, 0.2.8315): `test_codegen_run_location_unit.py` (14 tests, 20 cases) pins the
  run file name's round trip and its refusal of an empty id, five other file names that carry no run id (5 cases),
  the compiler naming the code object after its run, the executor locating a failure in its own run, inside a
  function an earlier run defined and at the room line that called library code, without text when the run's source
  is not kept or lacks the line, and adding no location to a success; `runtime_failed`'s location keys, each added
  only when set (3 cases); `run_id` on every payload (None for a result built without a transaction); and
  `CodegenSystem` keeping the sources of accepted runs only - a run that raised included, a refused one not - with
  cleanup clearing and deleting them, a second cleanup a no-op
- every room's command list (GitHub #339): `test_nexus.py`'s
  `test_every_room_command_list_ends_with_the_two_help_commands` (4 cases: the base, static, capability and codegen
  rooms) pins the list ending with `describe_commands` and `describe_command` once each, without `run_command` or
  `tool_definitions`, and `describe_commands()` covering exactly it. The codegen list pin gains the two help
  commands; the execute payload pins in `test_nexus.py`, `test_codegen_support_object_unit_matrix.py`,
  `test_codegen_output_capture_unit.py` and `test_codegen_system_unit_matrix.py` gain `run_id`; and
  `test_codegen_namespace_runtime_unit_matrix.py` hands the executor the run's kept source, as the engine does
- the spell-id registry (0.2.8327, GitHub #361; `test_spell_id_registry.py`, 5 tests, written failing first): a claim
  records a new owner and names the holder afterwards, the holder included; a release removes only the holder's own
  entry and repeats harmlessly; a move hands the entry on and refuses a source that does not hold it; cleanup empties
  the registry, makes a release a no-op and refuses a claim; and sixteen threads claiming one spell_id leave exactly
  one owner. `test_aether.py` and `test_aetheric_frame.py` read the registry where they read the retired frame links,
  sweeps and conjure preflight, and `test_aetheric_frame_cleanup_race.py`, which raced those reads against a frame's
  cleanup, is deleted with them
- the first-frame seal on Nexus's path (0.2.8336, C13 of GitHub #209; `test_aether.py`, 3 tests, each on a fresh
  Aether): a first `_create_frame` with a per-frame configuration installed seals process-wide spell ids off and
  freezes that configuration; with nothing installed it installs and freezes the defaults; and a second
  `_create_frame` seals nothing - a configuration placed on the Aether between the two (directly, since `configure`
  refuses a regime change once a frame exists) stays unfrozen and the first frame's regime stays in force. The first
  two were written failing first on 0.2.8335, the third is their guard
- the room's DevOps object (0.2.8338, GitHub #380; `test_rift_devops_system.py`, 13 tests, 37 cases, over
  `_RecordingConduit`, a stand-in conduit at the collaborator boundary that records each call to its two private
  reads and answers fixed values - real `IncidentRecord`s for the read): `RiftDevOpsSystem` refuses an empty Rift or
  room id; its id is a stable non-empty str of its own and its Rift and room ids are the ones given, all refused
  after cleanup; `list_incidents` hands `_list_incidents` None for no status and the member itself for each of the
  four values and members (8 cases), returning the records unchanged; another str ("OPEN", "closed", "", "open ")
  raises ValueError and another type (int, float, bool, bytes, tuple) TypeError, each with its exact
  `devops_list_incidents(status=...)` message and the conduit untouched; `validate_pending` hands
  `_validate_pending` None, an empty list, a list and a tuple as the very object given, returning the passed ids
  unchanged; a str, a set, a dict or an int raises TypeError naming the type, a non-str entry TypeError naming its
  type and value, an empty id ValueError, each with its exact `devops_validate_pending(spell_ids=...)` message and the
  conduit untouched; cleanup is idempotent, and afterwards the id and both methods raise "RiftDevOpsSystem has
  already been cleaned" without touching the conduit. The argument tests moved here from the tests of the former
  `Conduit.list_incidents` and `Conduit.validate_pending`, with the commands' wording
- the room DevOps commands (0.2.8338, GitHub #380; `test_command_system_devops_commands.py`, 15 tests, 30 cases
  since 0.2.8339, 27 at 0.2.8338): each real room command system (capability, codegen, static) is built over doubles
  of its Rift (one command projection, default frame "ops", a Nexus-frame lookup) and its room (no gate, no memory),
  its class-level Aether handle patched to answer the stand-in conduit, a real `RiftDevOpsSystem` attached to the
  capability and codegen ones. It pins each room's list - both, both, neither (the capability room's was the read
  alone at 0.2.8338) - right before the two help commands; the `describe_commands()` rows and signatures of the
  listed ones; their `tool_definitions()` (`conduit_id` the only required property, `status` an enum of the four
  values, `spell_ids` an array of strings, both defaulting to None, no other property, JSON-serializable);
  `attach_devops_system(None)` refused with TypeError; the static room's direct calls raising "This room has no
  DevOps system: ..."; `run_command` refusing an unlisted DevOps command - the static room's two, and at 0.2.8338 the
  capability room's `devops_validate_pending` - with `command_not_supported`; a conduit the frame's command ACL
  leaves out and a frame closed to commands refused with the lookup's ValueError, for each command in both rooms;
  each command's result in both rooms, direct and through `run_command`
  (`test_a_capability_room_dispatches_both_devops_commands_through_run_command`, which was
  `test_a_capability_room_dispatches_its_devops_read_through_run_command` at 0.2.8338); a cleaned DevOps system
  refusing the command; `devops_validate_pending` releasing the command lock while its check runs, in both rooms -
  another thread's `get_nexus_frame`, which takes the command lock, started inside the check must finish within 5
  seconds; and that Conduit has no `list_incidents` or `validate_pending` attribute. The conduit is untouched by
  every refusal
- every room's command list (GitHub #380): `test_nexus.py`'s
  `test_codegen_command_system_lists_selected_runtime_helpers_only` expects `devops_list_incidents` and
  `devops_validate_pending` between the research family and the two help commands
Key Files (C1):
- `tests/unit/melder/aether/test_nexus.py`
- `tests/unit/melder/aether/test_aether.py` (the first-frame seal on `_create_frame`, C13 of #209, 0.2.8336)
- `tests/unit/melder/aether/test_spell_id_registry.py` (the spell-id registry, 0.2.8327)
- `tests/unit/melder/aether/test_codegen_validation_strategy_unit_matrix.py` (binding forms, GitHub #337)
- `tests/unit/melder/aether/test_codegen_output_capture_unit.py` (captured output, GitHub #337, 2026-11-21)
- `tests/unit/melder/aether/test_rift_configuration.py` (room output settings, GitHub #337)
- `tests/unit/melder/aether/test_command_catalog_unit.py` (the command line's reading rules, GitHub #339, 2026-11-22)
- `tests/unit/melder/aether/test_codegen_run_location_unit.py` (where room code failed, GitHub #339, 2026-11-22)
- `tests/unit/melder/aether/test_conduit_cloud.py` (callback lock boundaries and admission retry, 2026-10-19)
- `tests/unit/melder/aether/test_root_configuration_value_snapshots.py` (root configuration snapshots, 2026-09-30)
- `tests/unit/melder/aether/test_configuration_read_accessors.py` (configuration read accessors, 2026-09-29)
- `tests/unit/melder/aether/test_rift_runtime_contracts.py`
- `tests/unit/melder/aether/test_workstation.py`
- `tests/unit/melder/aether/test_command_system_direct.py`
- `tests/unit/melder/aether/test_static_rooms_managed_spell_quantity.py` (static rooms, 2026-10-15)
- `tests/unit/melder/aether/test_command_system_spell_id_lookups.py` (room lookups by spell_id, 2026-10-17)
- `tests/unit/melder/aether/test_lookup_container_repoint.py` (the address compare-and-set, 2026-10-25)
- `tests/unit/melder/aether/conduit/creations/test_creations_store_slots.py` (slots by binding, 2026-10-25)
- `tests/unit/melder/aether/test_frame_link_contract_profiles.py` (#271's races, catalogued 2026-11-08)
- `tests/unit/melder/aether/test_frame_link_runtime_contracts.py` (#271's races, catalogued 2026-11-08)
- `tests/unit/melder/aether/test_nexus_orchestration_and_lifecycle.py` (`remove_rift`'s order, catalogued 2026-11-08)
- `tests/unit/melder/aether/test_rift_gate.py` (the gate and its controller, catalogued 2026-11-09)
- `tests/unit/melder/aether/test_rift_gate_thread_tickets.py` (the gate's ticket model, 2026-11-09)
- `tests/unit/melder/aether/test_rift_devops_system.py` (the room's DevOps object, GitHub #380, 0.2.8338)
- `tests/unit/melder/aether/test_command_system_devops_commands.py` (the room DevOps commands, GitHub #380, 0.2.8338)

### Subcomponent: Aetheric Mediator Lifecycle Unit Cluster
Parent Component: Unit Test Suite
Purpose:
- verify owner-driven mediator/session teardown and public cleaned-state boundaries
- since 0.2.8341, the claim table's extension a nested call takes (`ClaimTable.try_extend`, GitHub #382)
Protects:
- repeated sequential cleanup remains harmless for the plane and its owned components
- a session cleans its owned request and staged records, preserves the borrowed holder and never
  runs inverse callbacks merely because it is being cleaned
- public inspection, mutation and record access begun after cleanup raise the cleaned-state error
- the extension of a joined call's plan (0.2.8341, GitHub #382; `test_claim_table_extend_unit.py`, 6 tests on a bare
  `ClaimTable` with crystallizer-kind identities): with `world` held EXCLUSIVE, a plan of `world` INTENT plus
  `frame:a` EXCLUSIVE is covered on `world`, whose claim stays EXCLUSIVE, and grants the free `frame:a`; a scope held
  in the requested mode is skipped with no second claim; all or nothing - another holder's EXCLUSIVE `frame:b`
  returns one block naming it and grants neither scope, the free `frame:a` included; an upgrade - EXCLUSIVE asked
  where the holder holds INTENT - returns one block naming the holder's own INTENT claim, which stays INTENT; another
  holder's compatible INTENT does not block; and an empty plan grants and refuses nothing
Lifecycle boundary (owner clarified 2026-09-28):
- teardown is serialized by the owner after use stops; a public entry check is not a lifetime lease
  against destruction by another caller. Eight simultaneous cleanup calls are outside this contract.
Key Files (C1):
- `tests/unit/melder/aether/aetheric_mediator/test_aetheric_mediator_unit.py`
- `tests/unit/melder/aether/aetheric_mediator/test_claim_table_extend_unit.py` (`ClaimTable.try_extend`, 0.2.8341)

### Subcomponent: DevOps Control Plane Unit Cluster
Parent Component: Unit Test Suite
Purpose:
- verify the per-frame control plane's capability flag and the Book flag RiskManager distils from its risk sets,
  on a real `SpellSystemStates` registry rather than a stub
- verify the registry's downstream walk from a notch and from every contract mark (0.2.8250), on the same real
  registry
- verify the 0.2.8335 control plane (GitHub #372): the RiskManager's reasons, its locked flag write and its
  lineage-settled announcement; the registry's read-only reads; the IncidentManager's lifecycle and records; and the
  ChangeControlManager's change-record queue with the TransactionMediator that writes it
Protects:
- `SpellState.non_resolvable` (0.2.8247; `test_spell_system_states_non_resolvable.py`, 34 tests): `update_flags`
  and `has_flag` leave validity alone and refuse a cleaned state; `clear_dirty` keeps the flag; `register_index`
  sets it for resolvable=False, clears it for True, keeps it with no capability only for an unchanged selection,
  refuses a non-bool before registering anything, writes it before the gate's RiskManager callback and
  re-publishes once when the flag changed on a lineage already gated; the published `non_resolvable_index_ids`
  follows every registration path, `unregister_index` and cleanup's tombstone, is replaced rather than mutated,
  and agrees with each lineage's flag
- RiskManager's distillation (0.2.8247; `test_risk_manager_non_resolvable.py`, 11 tests): a flagged lineage alone
  leaves the Book flag down while the risk sets keep it, one unflagged risky lineage raises it, `spell:` keys and
  removed lineages count, a registration that clears the flag raises the Book flag at its event - also in a
  borrower after a notch back to a lineage already gated - and `register_conduit` and `register_spell` write the
  flag once; the registry stub of `test_risk_manager.py` answers an empty set, so its 21 tests keep their meaning
- the downstream walk (0.2.8250; `test_spell_system_states_dependent_walk.py`, 17 tests): a walk from a lineage
  marks the chain downstream of it by edge (`impacted_by_dependency`, transitively dirty) and never the seed; a
  SpellContract consumer, in any Book, of a reached lineage's binding key gets the contract mark (`gated` +
  `contract_unvalidated`) and its own dependents the edge mark; a lineage reached both ways carries both; one
  with no recorded key is followed by edge only; a contract cycle across Books ends with the other lineage
  marked once; a dependent with no registered state is passed over; empty seeds mark and publish nothing; a
  walk publishes `gated` once per marked lineage, a second walk nothing, and gates every lineage it marks and
  never the seed (since 0.2.8337 on the lineage states: the dirty worklist is removed); `register_index` keeps
  the recorded key when given none and replaces it when given one, and
  `unregister_index` and cleanup drop it; `mark_contract_dependents_dirty` walks on from the consumers it marks
  and returns only them; and a walk on a cleaned registry raises the use-after-clean RuntimeError
- the late-bind marks (0.2.8316, #330; `test_spell_system_states_late_bind_marks.py`, 10 tests, 12 cases, a real
  registry): a late bind flags its state `late_bind_in_progress` and publishes spell id -> binding thread; a
  registration without a thread id marks nothing and leaves an open mark as it is; the published map is replaced,
  never mutated; clearing one mark leaves the others and no validity changes; clearing unknown or unmarked ids
  does not replace the map; `unregister_index` drops the mark; a thread id that is not an int (a bool included)
  is refused before anything registers; a cleaned registry refuses the read and the clear; sixteen concurrent
  late binds each publish their own thread
- a bind's commit compiles nothing (0.2.8328, #362; `test_change_control_manager_bind_commit_compiles_nothing.py`,
  6 tests, a Spellbook double; written failing first - 3 failed on 0.2.8327, 3 guards passed): the structural
  validator runs no phases for a bind and refuses no spell compiled broken, a notch's commit compiles none of its
  staged members either (since 0.2.8334, C15 of GitHub #209, written failing first; from 0.2.8328 to 0.2.8333 the
  test pinned that a notch still compiled a never-compiled member), a bind refused by a caller-installed structural
  validator propagates unchanged with no note (with a Book or none), and an aborted bind request ends cleanly. It
  replaces `test_change_control_manager_refused_bind_unwind.py` (0.2.8316-0.2.8327), removed with the undo
- the window end's flag write (`test_risk_manager_refresh_spellbook_flag.py`, a real registry; 4 tests on
  `refresh_spellbook_flag` from 0.2.8316, #330, until 0.2.8334): since 0.2.8335, with the method removed, its 5 tests
  close a window's reason (`close_window_reason`) and assert the flag the risk sets call for, True or False, False
  when nothing keeps it up, nothing written for a conduit with no bucket, an empty conduit id refused, and a cleaned
  manager refusing
- the reasons, the gate and the announcement (0.2.8335; `test_risk_manager_reasons.py`, 37 tests, 4 parametrized): a
  spell-level `valid` leaves the root-level reason of the lineage open; registration and retirement open no
  root-level reason; the non_resolvable exclusion applies at the root level but never to a `spell:` key or a window;
  an open window holds the flag until its own close, open and close are idempotent, a window survives a
  re-registration of its conduit and leaves with `unregister_conduit`, bad ids are refused and a conduit with no
  bucket changes nothing; `unregister_spell` and a registration drop the `spell:` keys at both levels; every flag
  write happens under the manager lock and two writes for one Book are serialized, the last matching the final sets;
  the settled announcement per Book (`validated`, `removed` with a Book and with None), listeners called with the
  lock released, a raising listener logged at ERROR and the next one run, a duplicate registered once; a retirement
  raises the flag and announces nothing; a seeding error propagates, leaves no bucket and writes the flag True; every
  public method refuses after cleanup, and cleanup tears the logger down last
- the registry's read-only reads (0.2.8335; `test_spell_system_states_dependents_of.py`, 10 tests): `dependents_of`
  follows edges and contract consumers across Books, excludes every seed and every index with no state, ends on a
  contract cycle, marks and publishes nothing, names what the marking walk marks, and is empty with no seed;
  `owner_spellbook_id` answers the recorded owner, None after `unregister_index` and for an unknown or empty id; both
  refuse after cleanup
- the verdict publishers propagate (0.2.8335): `test_conduit_resolution_state.py` (29 tests) - the spell-level and
  root-level setters propagate a raising callback, a bulk publish stops at the first raising entry, and root
  verdicts reach only the root-level callback; `test_spell_system_state.py` (22 tests) - `set_validity` and
  `clear_dirty` propagate after storing; `test_spell_system_states_non_resolvable.py` - `_republish_validity`
  propagates a failing callback; `test_spell_system_states_verdict_retirement.py` (15 tests) - one retirement report
  per registration and removal, under the registry lock, also for a missing lineage, and the lineage the spell-id map
  names for `forget_spell_resolution_verdicts`; `test_risk_manager.py` - a failing current-id lookup and a failing
  seeding read propagate, and a failing setter propagates from the window end. Each replaced a test that pinned the
  swallowing
- the incident lifecycle (0.2.8335; `test_incident_manager_lifecycle.py`, 30 tests, 3 parametrized): a root opens
  with every field; the same key refreshes and keeps the change that surfaced it; another Book's key opens another;
  one root and five dependents across two Books, linked both ways; dependents skip repeats and the root's own key;
  `validation_required` converts into `spell_broken` keeping id and change id; a dependent converts and leaves its
  former root's list; a `validation_required` request leaves a broken or dependent key as it is; argument errors
  leave nothing behind; `validated` resolves the Book's incidents but no dependent, `removed` resolves every kind,
  roots take their dependents; retention keeps 256 resolved and drops the oldest; records ordered open first,
  detached and frozen; threads opening one key leave one incident, and opens racing settlements keep each key
  consistent. With
  it `test_incident_manager_root_cause_of.py` (5 tests: the first error not superseded, a diagnostic naming the
  spell, the first ERROR diagnostic, the fallback code), `test_incident_record.py` (9 tests: frozen, details out of
  equality and hash, `value_details` turning an Enum member into its value and refusing an object, a non-str key and
  a set), `test_incident.py` (30 tests: labels move freely while unresolved and refuse a resolved incident, a
  resolution stands, refresh, convert and dependents, `to_record`) and `test_incident_manager.py` (14 tests, the
  per-event `create_incident` with its Book, lineage and root cause)
- the incidents' wiring (0.2.8335; `test_dev_ops_manager.py`, 61 tests, 4 new): the listener is registered before
  the RiskManager is published to the registry, an announcement reaches the IncidentManager, one after its cleanup
  changes nothing, and only the RiskManager's two outcomes are accepted
- the change records (0.2.8335; `test_change_control_manager_change_records.py`, 11 tests, 2 parametrized): the queue
  keeps the last 256, a tuple read before an append does not change, a non-record raises TypeError, cleanup is
  idempotent and the queue refuses afterwards, eight threads appending leave the last 256, the manager's mediator
  writes one record per root end, and `ChangeRecord` is frozen and refuses a wrong type, an empty id or type and an
  unknown outcome; `test_transaction_mediator_change_records.py` (13 tests): committed, aborted and failed root ends
  each write one record from the request, the staged metadata and the identity, a raising `on_end` after a commit
  keeps `committed`, a nested join writes one record at the root leave, a refused admission none, no writer none, a
  `begin_frame` session no initiator, a raising writer propagates after `on_end` and chains over a commit failure,
  non-text metadata gives None, and root ends on eight threads leave one record each
- late claims arbitrate (0.2.8327, GitHub #361; two tests in `test_embargo_manager.py`, written failing first): an
  extension into a key another request holds raises RuntimeError naming the key and its holder and records none of
  the new keys, and the request's own keys and free keys are accepted
- nothing swallowed (0.2.8343, GitHub #209; `test_spell_system_states_errors_surface.py`, 3 tests written failing
  first, a real registry over a mocked frame): a conduit resolution state whose cleanup raises makes the registry's
  cleanup raise it, a failed attach makes `set_risk_manager` raise, and a dropped state's failing cleanup makes
  `drop_conduit_resolution_state` raise once the state is out of the registry; in `test_spell_system_states.py`,
  `test_cleanup_raises_a_childs_failing_cleanup` does the same for a local topology (until 0.2.8343 it was
  `test_cleanup_tolerates_child_cleanup_failures` and pinned the swallowing)
- public reads (0.2.8345, GitHub #209; `test_spell_system_states_public_reads.py`, 4 tests written failing first, a
  real registry over a mocked frame): `adjacency_rows()` gives each registered lineage's spell id, its
  dependencies and its topology (None where none is registered), and a row's dependency set is a copy that leaves
  the lineage's own alone when changed; `local_topologies_by_spell_id()` is a copy of the map; both raise
  RuntimeError after cleanup
Key Files (C1):
- `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_non_resolvable.py` (2026-10-16)
- `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_public_reads.py` (0.2.8345)
- `tests/unit/melder/aether/dev_ops/change_control_manager/test_embargo_manager.py` (extension arbitration, 0.2.8327)
- `tests/unit/melder/aether/dev_ops/risk_manager/test_risk_manager_non_resolvable.py` (2026-10-16)
- `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_dependent_walk.py` (2026-10-16)
- `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_late_bind_marks.py` (2026-11-23)
- `tests/unit/melder/aether/dev_ops/change_control_manager/test_change_control_manager_bind_commit_compiles_nothing.py`
  (2026-12-10)
- `tests/unit/melder/aether/dev_ops/risk_manager/test_risk_manager_refresh_spellbook_flag.py` (2026-11-23; the window
  end since 0.2.8335)
- `tests/unit/melder/aether/dev_ops/risk_manager/test_risk_manager_reasons.py` (2026-12-15)
- `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_dependents_of.py` (2026-12-15)
- `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_errors_surface.py` (2026-12-20)
- `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_verdict_retirement.py`
- `tests/unit/melder/aether/dev_ops/spell_system_states/test_conduit_resolution_state.py`
- `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_state.py`
- `tests/unit/melder/aether/dev_ops/risk_manager/test_risk_manager.py`
- `tests/unit/melder/aether/dev_ops/incident_manager/test_incident_manager_lifecycle.py` (2026-12-15)
- `tests/unit/melder/aether/dev_ops/incident_manager/test_incident_manager_root_cause_of.py` (2026-12-15)
- `tests/unit/melder/aether/dev_ops/incident_manager/test_incident_record.py` (2026-12-15)
- `tests/unit/melder/aether/dev_ops/incident_manager/test_incident.py`
- `tests/unit/melder/aether/dev_ops/incident_manager/test_incident_manager.py`
- `tests/unit/melder/aether/dev_ops/test_dev_ops_manager.py`
- `tests/unit/melder/aether/dev_ops/change_control_manager/test_change_control_manager_change_records.py` (2026-12-15)
- `tests/unit/melder/aether/dev_ops/change_control_manager/test_transaction_mediator_change_records.py` (2026-12-15)

### Subcomponent: Managed Spell Pools Unit Cluster
Parent Component: Unit Test Suite
Purpose:
- cover the managed lifetime's runtime pieces under tests/unit/melder/aether/conduit/ (added 2026-10-15,
  0.2.8243-0.2.8246): the pool of one managed version (`ManagedSpellQuantity`), the Creations pool map, the
  release registry (`ReleaseManagedSpell`) and its lease (`ManagedSpellLease`), the meld doors' store readers
  and the owner stamp an ownership transfer moves
Protects:
- the pool in each mode (`test_managed_spell_quantity.py`): elastic keeps min(20, limit) idle with the kernel
  pools' stretch, settle and decay and never refuses; limited_quantity refuses at its limit before anything is
  built, unless an object came back after the plan's empty pop; a queue waiter is served by a release (the same
  object, no build) or by the place a destroyed or abandoned build frees, raises at its one deadline, and wakes
  with the torn-down error when the root is torn down; a release runs the reset names in order and never
  disposes; a raising reset destroys the object and its recorded children and frees its place; cleanup disposes
  the idle objects, then the children of objects out, then orphans, in one aggregated group, and leaves objects
  out to their holders; the pool keeps no reference to an object out; a rebind (0.2.8254) with equal settings keeps
  the band, and one with new settings takes a higher or smaller limit, a timeout and reset names, keeps every
  object alive and counted under a smaller limit (the fixed capacity evicting the oldest idle object at later
  releases), resizes the band from elastic to limited_quantity and back like a fresh pool, wakes a queue waiter
  into a raised limit, makes a limited pool turned queue wait, describes the new settings and leaves a torn-down
  pool alone
- the queue deadline across wake-ups (`test_queue_deadline_is_taken_once_across_wakeups`): the real reserve
  loop uses a controlled module-local monotonic clock and condition wake-ups. The remaining wait budgets
  decrease to the original deadline, and waking at or beyond it raises exhaustion with capacity unchanged;
  a finite wake sequence rejects restarted deadlines without depending on thread scheduling or wall time
- the pool under eight threads (`test_managed_spell_quantity_multithreaded.py`): limited_quantity 3 never has
  more than 3 objects alive or out; queue 2 never hangs and never exceeds 2; elastic ends with its count equal to
  its idle objects; six waiters on a full queue all wake with the torn-down error; a queue of 1 never hands one
  object to two leases; a ninth thread changing the limit between 3 and 5 against eight leasers leaves the count
  equal to the objects alive (0.2.8254) (see `### Flow: Managed Pool Stress Under Eight Threads`)
- the store (`test_creations_managed_quantities.py`): one pool per version, composed only for a managed spell
  in a live store; an idempotent ensure; a rebind under the same spell_id keeping the pool and giving it the new
  Spell's settings, with the store lock free while it runs (0.2.8254); a pool never in
  `_creations`; purge 0; clears that never touch a pool; pools cleaned before the disposable registry and newest
  first, their failures in the store's group; the `managed` extract/restore row (a replaced pool cleaned, its
  failures raised once the moved pool is in place); the registry calls at ensure, extract, restore and cleanup.
  `test_creations_discard_managed_quantity.py` pins the identity-checked discard: unregistered, never cleaned,
  removed once under concurrent callers
- the registry (`test_release_managed_spell.py`): one process singleton that Aether builds and cleans, a bare
  first construction refused, the reset hook; a release by exact class (a subclass never reaches its base's
  pool), the `spell_id` and `conduit` filters, the selected version preferred (a notch moves the preference)
  and every ambiguity named with its pools; `managed`, `release_all` (every object released, the failures raised
  together) and `describe`. `test_release_managed_spell_multithreaded.py` keeps releases routing while another
  class registers and unregisters, keeps 32 concurrent registrations and removals exact, and lets 64
  registrations racing the registry's cleanup land or raise the cleaned error
- the lease (`test_managed_spell_lease.py`): one release however often it is called; `with` releases on exit
  and when the block raises and never suppresses; a raising reset or a torn-down pool still ends the lease
- the meld doors (`test_meld_doors_managed_spell_quantity.py`): conduit purge answers 0 from the caller's
  store, the SpellSpace purge keeps refusing a managed spell, `meld_existing_spell` refuses it, and both live probes
  report the owner root's pool - an empty or unstamped pool is not live
- the owner stamp through a transfer (`test_transfer_of_ownership_owner_stamps.py`): the flip stamps the
  target's store, gate controller and caching posture; a rollback stamps back and discards and cleans only the
  pools the stamps composed; stamped parked members of every existence are re-stamped and rolled back; a
  raising stamp is still rolled back; a failed move puts the rows back before the stamps; a version staged
  before conjure moves unstamped, as before (stamping such versions is an open owner decision)
- the Conduit bind facade forwarding the managed options - the four, and since 0.2.8322 the five elastic
  retention settings - None when the caller leaves them out (`test_conduit_facade.py`)
- the elastic retention settings (0.2.8322, GitHub #351; `test_managed_spell_quantity_elastic_retention.py`, 19
  tests, 26 cases, every timing case on a fake clock): unset settings keep the defaults (baseline min(20, limit),
  no headroom, 1800 s, 10% per 600 s) and a set one replaces its own default alone; a baseline at the limit is a
  fixed-capacity pool whatever the timing; stretch headroom raises the target while a burst returns, a zero settle
  time keeps no burst and returns inside the settle window keep it; decay follows the bound percent and interval,
  missed steps apply together with one step trimmed per return, a zero baseline lets a settled pool drain and a
  zero percent still decays one object per step; a rebind with new settings re-sizes the band and destroys nothing,
  stretches with the new headroom while the old miss still counts, keeps a stretched target when the settings are
  equal, restarts the target at the baseline when any one setting differs, fixes the band on a move to
  limited_quantity (the timing back to the defaults) and sizes a move to elastic like a fresh pool. The Spell
  doubles of the seven managed modules above (`_SpellStub`, the meld doors' stub) carry the five settings as None
  since 0.2.8322, so they still stand for a Spell the pool reads
Key Files (C1):
- `tests/unit/melder/aether/conduit/creations/test_managed_spell_quantity.py` (the pool, 2026-10-15)
- `tests/unit/melder/aether/conduit/creations/test_managed_spell_quantity_elastic_retention.py` (2026-12-06)
- `tests/unit/melder/aether/conduit/creations/test_managed_spell_quantity_multithreaded.py` (2026-10-15)
- `tests/unit/melder/aether/conduit/creations/test_creations_managed_quantities.py` (the store, 2026-10-15)
- `tests/unit/melder/aether/conduit/creations/test_creations_discard_managed_quantity.py` (2026-10-15)
- `tests/unit/melder/aether/conduit/creations/test_release_managed_spell.py` (the registry, 2026-10-15)
- `tests/unit/melder/aether/conduit/creations/test_release_managed_spell_multithreaded.py` (2026-10-15)
- `tests/unit/melder/aether/conduit/creations/test_managed_spell_lease.py` (the lease, 2026-10-15)
- `tests/unit/melder/aether/conduit/meld/test_meld_doors_managed_spell_quantity.py` (meld doors, 2026-10-15)
- `tests/unit/melder/aether/conduit/conduit_ward/transfer/test_transfer_of_ownership_owner_stamps.py` (2026-10-15)

### Subcomponent: Crystallizer Unit Cluster
Parent Component: Unit Test Suite
Purpose:
- cover the hosted crystallizer root, configuration builder, spell-crystal
  graph extraction, and synthetic-module import/materialization behavior
Protects:
- the crystallizer as an Aether-hosted singleton that refuses a first init without
  Aether and activates only with an activated configuration
- spell crystals recording unknown import targets instead of skipping them
- synthetic modules that materialize, import nested package graphs, re-execute
  updated source on reload, allow a benign import cycle and surface a bad one
- per-frame spell worlds (0.2.8213-0.2.8214): the crystal's custody key (the bare id by default,
  "<id>@<frame>" per frame, the key statics, the facade reading the regime); two frames' copies coexisting in
  the record, with lookups, activity, removal, segment payloads and index grafts addressing one copy; the facade
  verbs needing the frame under per-frame ids and ignoring it otherwise; the retarget re-key; the impact read by
  payload id; restore stage 1 (install, both shortfalls, the missing key, the refusal) and per-Book translation
- the custody boundary (2026-10-10; moved to the owner's root-precedence answer on 2026-11-16, 0.2.8302, #327):
  the environment wins - a virtual environment nested in the user root, like one the root excludes, makes its
  packages site packages, never fingerprinted, their text never retained, walked only with descent on; user
  roots never make a module importable; `with_defaults()` takes the working directory as the user root, with
  descent off, and still leaves a project's `.venv` to site-package custody. `test_custody_strategies.py` pins
  the rule on `UserSourceCustodyStrategy` itself: an environment root, a user root configured inside an
  environment, and `site-packages`/`dist-packages` directories in any letter case
- one analysis pass asking each module question once (0.2.8302, #327; `test_crystal_analyzer_pass_dedup.py`,
  6 tests): a module imported from four places has its path resolved once and its custody matched once in a
  pass, every edge and fingerprint still recorded; since 0.2.8304 a second pass on the same analyzer reuses
  those answers and classifies nothing again, and since 0.2.8305 a new analyzer over the unchanged world
  copies the kept world and asks nothing; the environment roots are the site roots then `sys.prefix`,
  `sys.base_prefix` and `sys.exec_prefix`
- analyses reusing module answers (0.2.8304-0.2.8306, #331; `test_module_answer_cache.py`, 26 tests): a
  second analysis of an unchanged world resolves, matches and probes nothing and records what a fresh
  analysis records; a second spell from the same module copies the kept world without a walk, while another
  root walks; a reloaded or re-imported module is derived again, and a loaded module's file edited without a
  reload keeps its analysis with no stat; a module not imported is re-checked by its file and `sys.path`; a
  member submodule created later is seen once its importer is reloaded; a shared leaf is recorded once per
  walk; a described payload loads as an exact, independent copy, only into a fresh result; an analyzer
  retaining sources walks every time; a synthetic module with no physical copy is read on every analysis;
  supplied fact strategies derive every module; a cached path keeps no module alive; each map, worlds
  included, is LRU-bounded; site-package provenance reads installed metadata once until a site root
  changes; the policy roots resolve once per input and working directory; eight concurrent analyses (the
  GIL off) record the same result. Since 0.2.8306 a walk from a new root that shares modules with an earlier
  walk asks no module path and no custody kind for them and records what a fresh analysis records; an edge
  answer serves only the same module object, `__file__` and custody policy (with no object, the same
  `sys.path`); a synthetic import target is matched live on every walk; an edge answer keeps no module alive
  and its map is LRU-bounded; the heap-ordered load order and cycle error equal the sorted-list ones on
  acyclic, diamond and cyclic graphs. The syntax-memo pins of `test_crystal_analyzer.py` clear the module
  answers before their second analysis, so they still reach the memo beneath them
- managed options in the record (0.2.8242): a managed crystal records the mode's name, the limit, the timeout
  and the reset names in order; other crystals carry none of the four keys; a payload's options replay as bind
  keywords (none from a 4.1 record or another existence); RecordVersion 4.2.0 still read 4.1 records,
  and 5.0.0 refuses every 4.x record (0.2.8273). Since record 5.1.0 (0.2.8322, GitHub #351; three more tests, 11
  in `test_spell_crystal_managed_options.py`): an elastic crystal writes only the retention settings its binding
  set, a queue crystal none of the five, `managed_spell_options` returns all nine (an unset one None), and the
  replay passes a recorded setting under its bind name and None for one the payload lacks; the version test reads
  5.1.0 and still reads 5.0.0 and 5.0.1 records
- the binding hash in the record (0.2.8258; `test_spell_crystal_binding_hash.py`, 3 tests): a crystal
  records its spell's `binding_hash`, two bindings of one spell_id record two binding hashes, and a cleaned
  crystal refuses the read; RecordVersion was 4.3.0 then (5.0.0 since 0.2.8273, 5.0.1 since 0.2.8302, 5.1.0
  since 0.2.8322)
- every record older than 5.0.0 refused (0.2.8273; `test_record_version_and_json_contract.py`, 11 tests, 13
  cases): `RecordVersion.stamp` writes the current version (5.1.0 since 0.2.8322, the minor of #351's retention
  keys; 5.0.1 from 0.2.8302, a patch noting the custody change of #327) and the read gate passes the current major
  at any minor, refuses a
  newer major with the upgrade instruction and refuses a pre-versioning record, 0.9.0 and 4.3.0 - a record of an
  older major cannot promise that every version of an index is bound the way its first version was - naming the
  record, the reason and the remedy, to record the world again; `test_spell_crystal_managed_options.py` refuses
  the 4.1-4.3 records that carried the managed options
- the record's gates (`test_crystallizer_gates.py`, 5 tests; its enum case names CLEANED since 2026-11-08):
  minting or looking up a crystal on an inactive crystallizer raises RuntimeError; an activated sink refuses an
  unsupported twin with TypeError; `describe_profile` routes by an explicit name, the default while a named
  profile is active, and raises KeyError for an unknown one; `RecordedUnitState` has exactly enabled, disabled
  and CLEANED, each value its name. Its autouse fixture resets four roots after each test without booting a new
  Aether
Key Files (C1):
- `tests/unit/melder/crystallizer/test_crystallizer.py`
- `tests/unit/melder/crystallizer/test_crystallizer_configuration.py`
- `tests/unit/melder/crystallizer/test_spell_crystal.py`
- `tests/unit/melder/crystallizer/test_synthetic_module.py`
- `tests/unit/melder/crystallizer/crystal_loader_system/test_restore_spell_id_regime.py` (2026-09-30)
- `tests/unit/melder/crystallizer/crystal_analysis/test_custody_boundary_characterization.py` (2026-10-10)
- `tests/unit/melder/crystallizer/crystal_analysis/test_crystal_analyzer_pass_dedup.py` (#327, 2026-11-16)
- `tests/unit/melder/crystallizer/crystal_analysis/test_module_answer_cache.py` (#331, 2026-11-17)
- `tests/unit/melder/crystallizer/test_spell_crystal_managed_options.py` (record 4.2.0, 2026-10-15; 5.1.0, 2026-12-06)
- `tests/unit/melder/crystallizer/test_spell_crystal_binding_hash.py` (record 4.3.0, 2026-10-18)
- `tests/unit/melder/crystallizer/persistence/test_record_version_and_json_contract.py` (record 5.0.0, 2026-10-25)
- `tests/unit/melder/crystallizer/test_crystallizer_gates.py` (the record's gates; catalogued 2026-11-08)

### Subcomponent: MutationResearch Unit Cluster
Parent Component: Unit Test Suite
Purpose:
- cover the mutation-research root/configuration surface, session management,
  and placeholder mutation-conduit/frame cleanup guards
Protects:
- configuration defaults and a value-typed payload; a guaranteed default research
  set and unique set names; composition emission only while active
- activation that hydrates an untouched registry from the record and never
  clobbers live research; idempotent world-entry recording
- appends at constant cost (0.2.8306, #331): an append mints no undo-ring snapshot until the ring is
  read, `join` and `archive` mint the organization they start from (a restore brings it back), describing
  and reading the set mint nothing, and an append describes only its own node; the twin emitted from views
  equals a twin built from a fresh description, describes one node per append, still describes its
  composition after a restore and after the root's cleanup, keeps a refused add in step, and a caller
  mutating a twin read never reaches the live research
Key Files (C1):
- `tests/unit/melder/mutation_research/test_mutation_research_root.py`
- `tests/unit/melder/mutation_research/test_mutation_research_root_matrix.py`
- `tests/unit/melder/mutation_research/research_set/test_research_set_lazy_ring.py`
- `tests/unit/melder/mutation_research/test_mutation_research_twin_views.py`

### Subcomponent: Spellbook Runtime And Binding Unit Cluster
Parent Component: Unit Test Suite
Purpose:
- cover spellbook runtime/binding/configuration surfaces such as bind,
  scan-bind, spell state, spellbook creation-system behaviors, caching
  verification, and snapshot-style helpers
Protects:
- bind refusals: modules, Protocols bound as spells, existing objects and callables
  without `unique` existence, unnamed lambdas, a non-bool `resolvable` before the target is examined;
  the spell_id is the target's code digest (`Bind.spell_id_inspector` answers it), and two objects with
  identical code and data share one spell_id while a content difference keeps them apart, with no
  memory address in either (0.2.8257; `test_stable_spell_fingerprint.py` keeps its name)
- Spell hooks, mutation override and cleanup; SpellIndex hash/equality stability
  and its context manager; scan-bind of marked objects; configuration defaults,
  freeze and disposal priority; conjure cache-path classification and emission
- Spell constructor reflection (`test_spell_constructor_introspection.py`, four cases): VALUE-format
  signatures of the class and constructor retain Optional[ManagedSpellMode], None and keyword-only binding;
  Mock and MagicMock specifications record declared method calls and reject unknown members. This pins the
  NameError seen during ward/state-registry fixture setup on early Python 3.14, without weakening the spec.
- the target pass's dependency flags (0.2.8215): an owned, resolvable dependency with no plan and no published
  context is flagged `resolution_required` once (door epoch bumped, written under its own spell lock, ids
  sorted), and only when the pass succeeds; own plans, published contexts, existing creations, non-resolvable
  or borrowed spells, the target and already-flagged spells are left alone. The deferred lane that reads the
  flag is pinned in the aether tree's `test_meld.py`: a spell that is neither an existing creation nor its
  Phase 5 root runs the full target pass and must read resolution-valid; a failed pass re-flags and re-raises
- scan_bind option parity (0.2.8228): the new options' defaults and storage (resolvable kept as given,
  disposal names and metadata snapshotted at decoration, bare strings and the reserved keys refused (24 then; 33
  since 0.2.8322, with the four managed options and the five elastic retention settings), the
  reserved set checked against the bind chain's signatures), the immutable declaration, scanned
  registrations matching direct binds (native policy, Book disposal order under both priorities, Protocol
  definitions, Bind's refusals) and discovery - undecorated subclasses, instances of a decorated class,
  metaclass declarations and attribute-answering proxies skipped, a directly decorated instance bound as a
  unique-only existing object, aliases bound once, distinct collisions and rescans still raising,
  wraps-based wrappers kept
- the internal-registration guard's identity (2026-10-10): a user subclass of a guarded class registers, an
  instance of one is refused while staying usable, and the guard compares `(module, qualname)` strings - a
  class under another top-level package passes, a user class claiming a Melder identity is refused - with
  every manifest entry rooted at `melder`
- managed bind options (0.2.8242; `test_bind_managed_spell_options.py`): the mode vocabulary and the elastic
  defaults (limit 256, no timeout, no resets); every refusal - an option on another existence, a function,
  method or existing object, an unknown mode, a bad limit, a timeout outside queue or not finite and positive,
  reset names that are not a list or tuple naming methods of the class; one spell_id - the class's code
  digest - whatever the mode, limit, timeout and reset names (0.2.8257; the 0.2.8241 literal ids are
  retired; 0.2.8254 took the settings out of the id, and from 0.2.8242 to 0.2.8253 a
  `managed:<mode>:<limit>:<timeout>:<names>` part moved it); the index minted with that id; the decorator
  form and `spell_id_inspector` parity, which answers the class's code too. Around it:
  `scan_bind` storing, reserving and replaying the options (`test_scan_bind_managed_options.py`), the Spell's
  read-only properties (`test_spell_managed_spell_options.py`) and `SpellBinder.as_managed_spell_quantity`
  (`test_spellbinder_managed_options.py`)
- the member and its pool stamp (0.2.8241-0.2.8243): `managed_spell_quantity` appended after the six members,
  whose values do not move (`test_existence_managed_spell_quantity.py`); the resolution matrix counting seven
  members, the managed one supported for class spells only (`test_resolution_style_matrix.py`); an owner stamp
  ensuring the version's pool, and no pool for another existence or a stamp without a store
  (`test_spell_managed_quantity_stamp.py`); the selected-version probe, which answers instead of raising under a
  racing cleanup (`test_spell_index_selected_probe.py`); the parity test reading `scan_bind`'s signature in
  the FORWARDREF format (`test_scan_bind_option_parity.py`)
- the versions parked before conjure (0.2.8248; `test_spellbook_creation_system_parked_versions.py`):
  `define_conduit_into_spells` stamps each parked version once with the active loop's arguments (the root's id,
  name and store, its dynamic flag and gate controller, the caching posture; three postures), under the Book lock
  (a prober thread is kept out of it during every stamp); a parked existing object is stamped but not registered
  while an active one is; a parked version's resolution flag is left as it was; one raising parked stamp is
  logged with its id and the method tag while every other version is wired; a Book with nothing parked is wired
  as before
- the public notch target (0.2.8249; `test_conduit_notch_target.py`, 21 tests over the conduit conftest's stub Book,
  19 until 0.2.8335 and 16 until 0.2.8334; since 0.2.8335 the Book is handed the NOTCH request id as `change_id` and
  the metadata carries the `change_reason` as its value): by spell_id the Book's `_get_owned_spell` is asked and the
  resolved version reaches the transaction metadata, `_notch_spell` (with `validate=True`) and the fan-out; an owned
  `spell` passes through;
  `change_reason` is passed on, and so is `validate=False`; the active version by spell_id does not fan out; both or
  neither target, a non-str spell_id, a str given as `spell`, a `validate` that is not a bool, an unknown spell_id,
  another index's version by spell_id and by object, a Spell the Book does not own and a stale Spell are refused with
  no transaction started and the seam not called; a target moved after the first check is refused inside the window
  with the transaction ended as failed; an automatic conduit still raises the dynamic-mode RuntimeError before the
  Book is asked. Since 0.2.8334 (C15 of GitHub #209) the stub Book's `_notch_spell`, which runs the conduit's
  fan-out hook, returns no check error (it returned the Spell it was handed), and
  `test_a_check_error_the_book_returns_is_raised_after_the_notch_commits` pins the conduit raising the very
  SpellbookValidationError the Book returns, after `end_transaction(expected_type="notch", success=True)` and with
  the fan-out run (the outgoing version's copies parked, the index notch emitted)
- the index moves by spell_id (0.2.8249, the owner's extension; `test_conduit_index_move_target.py`, 16 tests over
  the same stub Book): for `add_to_spell_index` and `remove_from_spell_index` a spell_id is resolved through
  `_get_owned_spell` and the resolved Spell reaches the transaction metadata, the Book's entry and the index-link
  fan-out (add: the member added on the target and removed from the source); `spell=` passes through without
  asking the Book; both or neither, a non-str spell_id, a str given as `spell` and an unknown spell_id are refused
  in the verb's own words with no transaction started, the Book's entries not called and nothing fanned out; an
  automatic conduit raises the dynamic-mode RuntimeError before the Book is asked
- the borrower Book's contract marks (0.2.8250; six tests in `test_spellbook.py`): an add, a park, a
  reactivation and a removal of an active contracted copy, and a clear of a peer's copies (by the key each
  active copy is filed under), each mark the Book's consumers of the copy's key (`gated` +
  `contract_unvalidated`); a parked copy's change and any change before conjure mark nothing; each mutator marks
  once, after it releases the Book lock; a mark that raises is logged and propagates with the map change left
  published
- the meld gate and its catch-up (0.2.8250; the aether tree's `test_meld.py`, 97 tests): a `valid` contract
  consumer melds with no contract lookup, verdict write or 5-11 pass; a marked consumer whose provider is
  present reruns its structure and rebuilds once (`structure_changed`), and one whose provider is gone raises
  SpellbookValidationError - three tests that replace the retired per-meld scan's five; before a spell
  compiles, the catch-up refreshes each stale dependency its plan expands with the dependency's owner Book,
  under its rebuild window and then its lock, and resets that dependency's plan (an existing creation's
  excepted); it takes a recorded target to its lineage's current version, follows a contract socket through
  the Book's active copy, walks a refreshed dependency's new topology, refreshes a shared dependency once,
  rechecks staleness under the lock and holds no lock while it walks; it leaves a `valid` dependency alone,
  raises SpellbookValidationError naming a broken dependency (pinned `invalid`) or one left gated, and does not
  walk for a spell that will not compile; the deferred lane runs it before its pass and the gate leaves it to
  that lane
- one version, one copy (0.2.8251; three tests in `test_spellbook.py`, one parametrized): removing a parked
  version beside the active copy of another version of its index removes only the parked copy and marks nothing,
  and removing the active version then marks its consumers; a spell_id the Book holds no copy of raises the
  not-found RuntimeError and leaves the active copy; both versions removed in either order leave no copy, active
  or parked, and an empty set of borrowed spell_ids
- spell identity is the code (0.2.8257-0.2.8258): `test_spell_code_digest.py` (35 tests, 69 cases) pins
  what moves a spell_id - a class's code (TestClassCode), a change inside a method body (TestInsideAMethod),
  functions and values (TestFunctionsAndValues), an existing object's class and data (TestExistingObjects)
  - what runtime state does not count (TestRuntimeStateDoesNotCount) and the digest's contract
  (TestContract); `test_spell_code_digest_libraries.py` (9 tests) names installed third-party code by its
  distribution version, digests an application class over an installed base by its own code, counts a
  decorator and the function it wraps and a dataclass default factory, and leaves out a class a
  class-level value names and a module-level helper a method calls; `test_binding_manifest.py` (7 tests,
  20 cases) moves the binding hash with every manifest field and the disposal order, writes equal
  settings alike and pins the hash's SHA256 input and `describe()`; since 0.2.8322 (GitHub #351; 10 tests, 27
  cases) it also pins that an unset retention setting stays out of the hashed text, so an unset binding keeps the
  twelve-field hash, that any set one - a zero included - moves it, that `describe()` gives the seventeen fields
  (an unset setting None) and that the two retention windows hash an int like the same float
- an index keeps its first binding (0.2.8273; `test_spell_index_binding_signature.py`, 5 tests, 11 cases):
  `SpellIndex.signature_of` gives the spellframe's kind (none, category, contract) and the address `Spell._key`
  normalizes to; `for_binding` records that signature with its first member selected; `check_admits` admits a
  version of the same kind and address, the case of its names aside, and refuses another address, or another
  kind at the same address, with a ValueError naming the verb, both bindings and the remedy; an index built
  without a binding admits nothing - Melder builds every index it stages onto with one, so reaching it is a bug
- the store key (0.2.8274; `test_spell_store_key.py`, 4 tests): `Spell.store_key` is the spell_id and the
  binding hash joined by ':'; the same binding gives the same key (the 2026-10-03 slot) and another existence,
  disposal list or binding name another; a cleaned Spell keeps its key
- a refused save at the Book (0.2.8266; six cases in `test_cache_runtime_verification.py`, over a cache stub
  whose `refuse_emit` makes `emit()` return False, as `CachingSystem.emit()` does for a save the operating
  system refuses): the Book's save seam returns False with the emit flag left cleared and saves again only once
  cache is staged again - one save per staging, not one per meld; the explicit save returns True when written
  and False when refused, through `Spell.emit_cache_file()` too; the conjure-end save leaves the flag cleared
  and logs no error of its own
- the elastic retention settings at the binding seams (0.2.8322, GitHub #351): `test_bind_elastic_retention_options.py`
  (16 tests, 78 cases, over stub Spell, examiner and Book) - an elastic binding hands the Spell five Nones when it
  sets none and its settings normalized when it does (ints as ints, seconds as floats), each one independent; the
  range boundaries bind; the baseline is bounded by the default limit 256 too; a setting is refused outside
  `elastic` (several named in one message), on another existence, as a bool or a string, as a float where an int
  is expected, out of its range (a baseline above the limit naming the limit), a settle time negative or not finite
  and a decay interval not finite and positive - each before a Spell is built; and every variant gets the class's
  one spell_id. `test_spell_elastic_retention_options.py` (6 tests, 14 cases): the five read-only properties, None
  when unset, never in `metadata`, in the binding manifest (a set one moves the hash), refusing a cleaned Spell.
  `test_scan_bind_elastic_retention_options.py` (8 tests, 12 cases): a declaration stores them as given, the five
  names are reserved metadata keys, the repr names them, a scan replays them into `Spellbook.bind` (None when
  undeclared), a real Book scans an elastic class with them normalized, and Bind refuses a scanned setting on a
  limited_quantity declaration at scan time. `test_spellbinder_elastic_retention_options.py` (5 tests):
  `as_managed_spell_quantity` stages them under their bind names, None when unset, the next registration inherits
  none, the bind passthrough carries them, and a cleaned binder refuses
- the Book's digest id (0.2.8325, GitHub #358): `test_bind_spell_id_for.py` (2 tests, 4 cases, over a stub Book) -
  `Bind.spell_id_for` gives the inspector's id for a class, a function and an existing object, the first time and
  again from the memo, and a cleaned Bind refuses with the cleaned RuntimeError
- the bind window record (0.2.8335, GitHub #372; C16 of #209): `test_bind_window.py` (6 tests, 1 parametrized) - a
  new window holds its id and nothing else, late binds and staged spells are kept in bind order, the reads are
  detached tuples, cleanup never cleans the borrowed spells and is idempotent, and every method but cleanup refuses
  afterwards; in `test_spellbook.py` (145 tests; 3 new, 1 retired) a window record is created, joined, staged and
  popped per request id, a missing record raises RuntimeError naming its request id, and only construction and the
  setter assign the Book's validation flag - replacing the test of the Book-level window helpers
- the conduit's 0.2.8335 verbs over stubs (GitHub #372), private since 0.2.8338 (GitHub #380), so these test the
  private `Conduit._list_incidents(status)` and `Conduit._validate_pending(spell_ids)`: `test_conduit_list_incidents.py`
  (5 tests, 1 parametrized, 8 cases - the Book's records from the frame's IncidentManager, each of the four status
  members handed to `list_records` as itself, a cleaned conduit refused before anything is read, a read in an
  automatic frame, a lesser listing its root's Book; it read 7 tests, 3 parametrized, until its status-as-str and
  refusal tests moved to `test_rift_devops_system.py` at 0.2.8338); `test_conduit_validate_pending.py` (9 tests - an
  automatic frame returning `()`, a cleaned conduit refused, every unresolved `validation_required` lineage checked in
  list order, the deferred lane for a flagged spell only, a lineage gone or a resolvable=False version skipped,
  `spell_ids` narrowing, one error after the batch whose first line begins "devops_validate_pending:", a non-verdict
  error stopping it; it read 10 tests until its bad-`spell_ids` test moved to `test_rift_devops_system.py`);
  `test_conduit_untyped_end_transaction.py` (6 tests - the Book's
  bind end when the innermost session is its bind session, the mediator's frame otherwise, the typed ends unchanged);
  `test_conduit_change_records.py` (10 tests, 1 parametrized - `cleanup_spell`'s one record: committed with its
  targets, no index when the disposal kept it, `failed` for a refused disposal or a failed destroy emission with the
  error unchanged, values read before the disposal, a record-write failure raised after it, none for a refused
  argument, posture or automatic frame, no initiator on a lesser); `test_conduit_validate_resolution_incidents.py`
  (6 tests - one root per broken spell and the same error re-raised, a recording failure a note with the next spell
  still recorded, the post-open check, the own-Book pin, nothing in a clean run, and no phase and no record in an
  automatic frame, where until 0.2.8347 the run's error went up unrecorded)
- the whole-Book check behind the creation gates (0.2.8347, GitHub #392): `test_conduit_resolution_validation.py` pins,
  over stand-in spells with real gates, that both runs of a dynamic `validate_resolution()` find every gate of the Book
  closed and leave it open, also when a run raises, and that in an automatic frame it runs neither, whatever
  `refresh_structural` says, and returns the recorded state. `test_creation_context_rebuild.py` gains six tests for the
  window: a meld that stays inside is named and no other spell, one deadline over three gates, a gate that another
  window holds is waited for no longer than the deadline, a spell disposed before the window opens or while it waits at
  another gate is left out, and the lock of a gate that ends while the window waits for it is let go
- the meld gate's producers (0.2.8335, GitHub #372): `test_meld_incident_producers.py` (21 tests) - P3 opens the
  spell's root and its error names the incident, the post-open check settles a lineage whose reasons closed first, an
  automatic Meld records nothing, a lineage with no recorded owner is pinned to the spell's own Book; a recording
  failure is a note; P4 names the melded consumer, leaves out one with no open reason, and the stale walk hands the
  melded spell to the refresh; P5's two shapes (a raising pass, chained with its diagnostics; a verdict left not valid
  by a visibility failure), its pin to the Meld's Book, a failed diagnostics read becoming a note, nothing for an
  automatic Meld; C4 (a failure only restating a broken dependency opens nothing, unless an error of its own names the
  target); the deferred lane's two P5 shapes (U25); and `_run_full_target_pass` running whatever the verdict reads,
  reporting both shapes and refusing a Meld with no resolution conduit. Since 0.2.8338 (GitHub #380) the incident
  line every preface ends with (`_incident_line`) reads "(devops_list_incidents in a Nexus capability or codegen
  room)." where it read "(Conduit.list_incidents())."
- a reactivated borrowed copy's announcement (0.2.8336, C14 of GitHub #209; `test_spellbook.py`, 2 tests over the
  contracted-Book stub): once conjured, a reactivation announces to the collection-dependent watchers exactly the keys
  an add of the same copy announced, with the Book lock released (written failing first on 0.2.8335); before conjure
  it announces nothing, as an add does not (its guard)
- the RiskManager helpers let its errors through (0.2.8344, GitHub #209; `test_spellbook.py`,
  `test_risk_manager_helpers_reach_the_frames_manager_and_let_its_errors_through`, rewritten from the test that
  pinned the swallowing and the `None` lookup, and failing first on 0.2.8343): each helper calls its verb on the
  frame's RiskManager reached through `_get_required_devops_manager`, a RiskManager error raises out of each, and a
  failed frame lookup raises. Three conjure tests that hold dummy spells stub the conduit's registration: the
  frame's RiskManager cannot seed a bucket from them, which the swallowed error hid until 0.2.8344
Key Files (C1):
- `tests/unit/melder/spellbook/test_spellbook.py`
- `tests/unit/melder/spellbook/test_spell.py`
- `tests/unit/melder/spellbook/test_spell_constructor_introspection.py`
- `tests/unit/melder/spellbook/test_scan_bind.py`
- `tests/unit/melder/spellbook/test_scan_bind_option_parity.py` (scan_bind option parity, 2026-10-10)
- `tests/unit/melder/spellbook/test_spellbinder.py`
- `tests/unit/melder/spellbook/test_cache_runtime_verification.py`
- `tests/unit/melder/spellbook/configuration/test_configuration.py`
- `tests/unit/melder/spellbook/bind/test_bind.py`
- `tests/unit/melder/spellbook/bind/test_spell_index.py`
- `tests/unit/melder/spellbook/bind/test_stable_spell_fingerprint.py` (address-free fingerprints, 2026-09-26)
- `tests/unit/melder/spellbook/bind/test_internal_registration_identity.py` (guard identity, 2026-10-10)
- `tests/unit/melder/spellbook/test_spellbook_creation_system_dependency_flags.py` (target-pass flags, 2026-09-30)
- `tests/unit/melder/spellbook/bind/test_bind_managed_spell_options.py` (managed bind options, 2026-10-15)
- `tests/unit/melder/spellbook/test_scan_bind_managed_options.py` (2026-10-15)
- `tests/unit/melder/spellbook/test_spell_managed_spell_options.py` (2026-10-15)
- `tests/unit/melder/spellbook/test_spellbinder_managed_options.py` (2026-10-15)
- `tests/unit/melder/spellbook/test_existence_managed_spell_quantity.py` (2026-10-15)
- `tests/unit/melder/spellbook/test_spell_managed_quantity_stamp.py` (2026-10-15)
- `tests/unit/melder/spellbook/bind/test_spell_index_selected_probe.py` (2026-10-15)
- `tests/unit/melder/spellbook/test_spellbook_creation_system_parked_versions.py` (parked versions, 2026-10-16)
- `tests/unit/melder/aether/conduit/test_conduit_notch_target.py` (public notch target, 2026-10-16)
- `tests/unit/melder/aether/conduit/test_conduit_index_move_target.py` (index moves by spell_id, 2026-10-16)
- `tests/unit/melder/spellbook/bind/test_spell_code_digest.py` (the spell_id is the code, 2026-10-18)
- `tests/unit/melder/spellbook/bind/test_spell_code_digest_libraries.py` (installed code, 2026-10-18)
- `tests/unit/melder/spellbook/bind/test_binding_manifest.py` (the binding hash, 2026-10-18)
- `tests/unit/melder/spellbook/bind/test_spell_index_binding_signature.py` (an index's binding, 2026-10-25)
- `tests/unit/melder/spellbook/test_spell_store_key.py` (the store key, 2026-10-25)
- `tests/unit/melder/spellbook/bind/test_bind_elastic_retention_options.py` (elastic retention, 2026-12-06)
- `tests/unit/melder/spellbook/test_spell_elastic_retention_options.py` (2026-12-06)
- `tests/unit/melder/spellbook/test_scan_bind_elastic_retention_options.py` (2026-12-06)
- `tests/unit/melder/spellbook/test_spellbinder_elastic_retention_options.py` (2026-12-06)
- `tests/unit/melder/spellbook/bind/test_bind_spell_id_for.py` (0.2.8325)
- `tests/unit/melder/spellbook/test_bind_window.py` (0.2.8335)
- `tests/unit/melder/aether/conduit/test_conduit_list_incidents.py` (0.2.8335)
- `tests/unit/melder/aether/conduit/test_conduit_validate_pending.py` (0.2.8335)
- `tests/unit/melder/aether/conduit/test_conduit_untyped_end_transaction.py` (0.2.8335)
- `tests/unit/melder/aether/conduit/test_conduit_change_records.py` (0.2.8335)
- `tests/unit/melder/aether/conduit/test_conduit_validate_resolution_incidents.py` (0.2.8335)
- `tests/unit/melder/aether/conduit/meld/test_meld_incident_producers.py` (0.2.8335)

### Subcomponent: Spellbook Compiler Unit Cluster
Parent Component: Unit Test Suite
Purpose:
- cover current-surface `spell_compiler` classes and the retained legacy
  `spell_crafter` compatibility subtree that still anchors many low-level DAG,
  validation, topology, and system tests
Protects:
- the compiler system's owned surfaces and phase delegation; Phase 1 building once
  and honouring cancellation; the phase 2-5 codegen IR shape and deterministic
  signature hashing; the validation-strategy registry and Phase-6 validity gating
- key-set plan lowering (`test_site_plan_lowering.py`): demand, placement, guard
  order, call shape, unresolved inputs, and the store a miss's `many` children register in (the meld's
  innermost scope, as at the plan top, with no adoption line; 0.2.8267)
- copied pool reads (`test_compiler_pool_snapshot_reads.py`): Phases 3, 5 and 6 and
  the Phase-8 walk survive a pool that grows while iterated, and Phase 5 skips an
  entry with no registered state (see `### Flow: Concurrent-Writer Stand-In`)
- the door-held root (0.2.73): the normal plan of a `unique_per_conduit` or
  spellspace root does not take the slot guard its route door already holds;
  every other site and plan keeps its guard, and the root's miss registers its `many` child in the
  innermost scope (0.2.8267) (`test_site_plan_door_held_root.py`)
- canonical address collisions (2026-09-28): same-name entries at distinct addresses remain valid;
  case/default aliases and different display names at one address still collide, with identical
  results through fresh and pass-cached validation (`test_duplicate_spell_name_strategy.py`).
- the managed site (0.2.8245; `test_site_plan_lowering_managed.py`): an automatic owner's pool bound as a plan
  constant, a per-creation read elsewhere and the missing-pool error; the lease taken right before its
  consumer, one leasing site per consumer and one lease per injection path; the reserve-first miss (a refusal
  at the limit builds nothing, a queue lease is served by a release); every lease given back when a sibling,
  the consumer or its publication fails or a shared consumer loses its cold race, failed returns kept as notes
  or one group; disposal-bearing children recorded with the object and disposed when its build fails; overrides
  that remove the site, build it fresh and unpooled, or apply only on a miss; unresolved inputs refused before
  a place is reserved
- the seams a managed spell passes (0.2.8241-0.2.8245): per-path instance keys and occurrences, the manifest's
  "managed" route key, door rows reusing the `many` templates and `rows_contain_managed_step`
  (`test_managed_dispense_seams.py`); route family "managed" (`test_spell_artifact_processor_core.py`); the
  solo family declining a managed spell and many_only a graph holding one (`test_codegen_plan_discovery_core.py`);
  the singleton specializer keeping the plain door (`test_generalized_specializer_wrapper.py`); Phase 6 ranking
  a managed spell with `unique` - it may hold unique, managed and many, never a narrower lifetime, and any
  holder may hold it (`test_scope_ordering_strategy.py`)
- the lost-provider warning (0.2.8250): Phase 4's presence check names the contract key and the remedy -
  contract one from a linked conduit (`add_index_to_contract`, or `add_spell_to_contract` for one version) and
  meld again (`test_contract_provider_presence_strategy.py`); Phase 4 gates a lineage on exactly the warnings
  the validation report lists as a spell's reason, and a warning the report only counts leaves it valid
  (`test_compiler_phase_4.py`)
- store keys in emitted code (0.2.8274; `test_store_key_emission.py`, 4 tests, real stores and fake spells
  whose store key differs from their spell_id): a shared site's plan binds `sid0` to the store key and publishes
  through `register_slot` once; a disposal-bearing `many` registers every object under its store key in one
  record; a door returns the object filed under the store key without building; the solo templates publish a
  slotted object and register a `many` under the store key; nothing is filed under the bare spell_id. The
  lowering, door-held-root, managed-site, compiler-core, emission-contract and specializer tests read the
  store key their fakes carry
- the HIDDEN_PROVIDER refusal (0.2.8281; `test_hidden_provider_strategy.py`, 11 tests, 12 cases, over stub
  spells and Books): Phase 4's `HiddenProviderStrategy` refuses each UNRESOLVED_INPUT socket Phase 3 recorded
  with hidden candidates - one error per socket, in socket order - in the annotation form (`lookup`
  "annotation", the expected type, the dependency key, each candidate's address and the `SpellMap` that reaches
  it) or, for a `SpellMap` default, in the SpellMap form; a copy the Book borrows from a peer is named exactly as
  an owned one is (STEP 3 of the patch); a candidate found nowhere reads `spell id <id>` and the remedy then
  names no SpellMap; a socket without hidden candidates, a NORMAL collection socket and an AMBIGUOUS_INPUT are
  left alone; without Phase-1 requirements the parameter name stands in for the type; a set cancel event raises
- the renderer the hidden-provider texts share (0.2.8281; `test_hidden_provider_report.py`, 17 tests, 29
  cases): `HiddenProviderReport` describes a candidate by its frame kind (a Protocol by name, a category as
  itself, bare as None, an unfound id alone), says where the class is bound, renders the lookup that reaches
  each candidate per shape - `SpellMap(spellframe=Greeter, binding_name='english')`, `SpellMap(English,
  binding_name='v1')`, `list[Greeter]`, `list['greeters']` - orders entries by address, None first, offers the
  Protocol annotation for one Protocol frame only, counts the SpellMaps shown before its remedy points at one,
  and writes the whole annotation, SpellMap, empty-list, UnresolvedInputError and Phase-3 runtime texts
- the empty class list's text (0.2.8281; `test_empty_collection_strategy.py`, 3 tests, 5 cases): with nothing
  bound, `collection_socket_no_providers` keeps its automatic ERROR and dynamic WARNING texts byte for byte;
  with the class bound only under a Protocol frame it names the address and `list[Greeter]` at the mode's
  severity (dynamic stays a WARNING and injects []) and lists `hidden_candidates` in its details; a hidden id the
  spell lookup does not hold keeps the plain text
- what a whole-Book run owns (0.2.8346, GitHub #384; `test_resolution_run_artifacts.py`, 5 tests on real blueprints
  and indexes): reading `ResolutionRunArtifacts` before phase 5 stored anything raises RuntimeError naming phase 5, a
  Book with no root is readable, a taken blueprint is handed over once and survives the run's end while the index and an
  untaken one do not, a second `store` ends the first one's results, and an ended run refuses every use and ends once;
  `test_spell_compiler_system.py` pins that the system passes its own holder to phases 5 to 7 and ends it, and the
  phase 5 to 7 modules pin that the pair goes to the run and a target-local pass keeps its own on the target
Key Files (C1):
- `tests/unit/melder/spellbook/spell_compiler/test_spell_compiler_system.py`
- `tests/unit/melder/spellbook/spell_compiler/test_spell_compiler.py`
- `tests/unit/melder/spellbook/spell_compiler/support/compiler_test_support.py`
- `tests/unit/melder/spellbook/spell_compiler/phases/test_compiler_phase_1.py`
- `tests/unit/melder/spellbook/spell_compiler/phases/test_shared_compiler_executions.py`
- `tests/unit/melder/spellbook/spell_crafter/validation/test_validation_system.py`
- `tests/unit/melder/spellbook/spell_crafter/dag/test_dag_index.py` (PathRegistry only since 2026-09-26)
- `tests/unit/melder/spellbook/spell_crafter/system/test_spell_system_validation_system.py` (since 0.2.8335 a
  failing spell-level write, and a failing later recording call, propagate and stop the calls after them; 26 tests)
- `tests/unit/melder/spellbook/spell_compiler/shared_assets/test_site_plan_lowering.py` (key-set plans, 2026-09-26)
- `tests/unit/melder/spellbook/spell_compiler/phases/test_compiler_pool_snapshot_reads.py`
- `tests/unit/melder/spellbook/spell_compiler/shared_assets/test_site_plan_door_held_root.py`
- `tests/unit/melder/spellbook/spell_crafter/validation/strategies/test_duplicate_spell_name_strategy.py`
- `tests/unit/melder/spellbook/spell_compiler/shared_assets/test_site_plan_lowering_managed.py` (2026-10-15)
- `tests/unit/melder/spellbook/spell_compiler/test_managed_dispense_seams.py` (2026-10-15)
- `tests/unit/melder/spellbook/spell_compiler/shared_assets/test_store_key_emission.py` (store keys, 2026-10-25)
- `tests/unit/melder/spellbook/spell_crafter/validation/strategies/test_hidden_provider_strategy.py` (2026-11-07)
- `tests/unit/melder/spellbook/spell_crafter/validation/test_hidden_provider_report.py` (2026-11-07)
- `tests/unit/melder/spellbook/spell_crafter/system/validation/test_empty_collection_strategy.py` (2026-11-07)
- `tests/unit/melder/spellbook/spell_crafter/system/test_resolution_run_artifacts.py` (#384, 0.2.8346)

### Subcomponent: Package Root Unit Cluster
Parent Component: Unit Test Suite
Purpose:
- cover what `import melder` publishes and pins: the root surface, the metadata
  modules, the internal registration guard, the annotation guard and the packaged
  system documents; and, since 2026-11-08, that no scratch-named module ships in the package
Protects:
- every `__all__` name resolving on the root to the concrete-path object (identity,
  not equality), user-held surfaces and catchable errors reaching the root, and
  internal depths such as `ConduitWard` staying off it
- one version truth: `__version__` is the metadata literal, generated build assets
  are stamped for it, and `py.typed` ships beside the package
- internal classes refused by bind through the manifest (the test sets up its own
  world; see `### Flow: Singleton Reset And Re-Boot`)
- the system-document views: construction imports nothing deferred, slices are
  exact, refusal never reads as empty, graph walks terminate on cycles, and search,
  impact and cite stay index-shaped
- the managed surface (0.2.8244): `ManagedSpellMode`, `ReleaseManagedSpell`, `ManagedSpellLease` and
  `ManagedSpellExhaustedError` on the root and in `__all__`, each the concrete-path object, while the pool
  class `ManagedSpellQuantity` stays off the root
- no scratch module ships (0.2.8284; `test_package_ships_no_scratch_modules.py`, 1 test; GitHub #256): every
  `.py` file at any depth under the imported package's folder (`Path(melder.__file__)`'s parent, `src/melder`
  in a workspace run) is checked for "scratch" in its name, case aside, and each offender is named relative to
  the package; the 35-byte `generalized_cache_runtime_rows_SCRATCH.py` shipped in the wheel until 0.2.8284
Key Files (C1):
- `tests/unit/melder/test_package_public_surface.py`
- `tests/unit/melder/test_package_version_metadata.py`
- `tests/unit/melder/test_package_author_metadata.py`
- `tests/unit/melder/test_package_description_metadata.py`
- `tests/unit/melder/test_package_license_metadata.py`
- `tests/unit/melder/test_melder_registration_guard.py`
- `tests/unit/melder/test_annotation_integrity.py`
- `tests/unit/melder/test_system_documents.py`
- `tests/unit/melder/test_system_document_view.py`
- `tests/unit/melder/test_package_ships_no_scratch_modules.py` (no scratch module ships, 2026-11-08)

### Subcomponent: Build Assets Unit Cluster
Parent Component: Unit Test Suite
Purpose:
- cover the build-time asset runner and its builders (agent metadata, system
  documents) without importing `melder`
Protects:
- refusal above all: `--check` fails on a version change, a hand-edited artifact,
  a missing artifact, a schema drift or an empty asset root, reports every stale
  asset, and propagates its exit code
- byte-deterministic rendering, and source fingerprints that ignore checkout line
  endings
- the system-documents builder transcribing the source index rather than
  re-deriving ranges, refusing an index without its proof, and catching a one-byte
  edit by digest
- the owner's removal of `Package` (0.2.8321, GitHub #353): `test_package_left_melder_by_owner_ruling`, which
  pinned `Package` as parked pending that decision until then (`test_package_stays_pending_by_owner_ruling`),
  fails when any harvested key - pending, marked or exempt - names `melder.utilities.helpers.package`, so a stale
  manifest entry or a restored module is caught
Key Files (C1):
- `tests/unit/melder/build_assets/test_build_asset_runner.py`
- `tests/unit/melder/build_assets/test_system_documents_builder.py`
- `tests/unit/melder/build_assets/test_agent_metadata_builder.py`

### Subcomponent: Utilities Unit Cluster
Parent Component: Unit Test Suite
Purpose:
- cover the utility layer class by class: synchronization primitives, weak and
  pooled data structures, custom exceptions, helpers, the logger adapter, the
  caching system and the agent text reader
Protects:
- gate semantics the runtime depends on: creation gate and controller state and
  drains; load-gate holder rules (one labelled holder, the holder passes free,
  foreign threads wait); phase-scheduler failure semantics (fail-fast, timeout,
  cancellation); latches and switches
- exception texts users read, above all the conjure validation report layout
  (`test_spellbook_validation_error.py`)
- `SignatureReflection` output for `TYPE_CHECKING`-only names; creation-cache
  persistence round trips; exact line accounting in the agent text reader
- the Cleanable cleanup contexts (0.2.8203): `using_cleanup()` and `async_using_cleanup()` clean up at
  most once and let the cleanup error propagate, chained to the block's error
- the elastic pool algorithm (0.2.8234), one test per rule with a fake clock: a miss records pressure, a burst
  is kept whole (with optional headroom, capped at `max_idle`), returns without pressure trim, decay waits for the
  settle time, steps per interval, catches up and stops at the baseline, a later miss postpones it, a fixed pool
  evicts without the clock, and a failing destroy keeps the rest of its trim pooled; concurrent band returns and a
  concurrent burst stay within bounds
- `ManagedSpellExhaustedError` (0.2.8243): the limited and queue texts - the limit, the timeout printed without
  trailing zeros, the two ways out - caught as a `MeldExecutionError`, with no inner cause
- the lost-provider reason (0.2.8250; five tests in `test_spellbook_validation_error.py`): a spell whose lineage
  a gating Phase-4 warning holds lists that warning as its reason instead of "No validation error was
  recorded"; other warnings stay counted beside it; the warning joins the hidden count when the spell shows
  errors; a spell with only that reason is still listed when conduit diagnostics are given; and
  `GATING_WARNING_CODES` is exactly `SPELL_CONTRACT_MISSING_PROVIDER`
- the notch refusal's preface (0.2.8262; `test_spellbook_validation_error_preface.py`, 11 tests): without a preface
  the message is unchanged; with one it is the first line and the report follows byte for byte, also for an
  error with no broken spells; a non-str, an empty or a multi-line preface (a newline, CRLF, a trailing break,
  U+2028) raises TypeError naming what it got
- a refused creation-cache save (0.2.8266; `test_caching_system_refused_save.py`, 11 tests on `tmp_path`, the
  refusal injected at `os.replace`, `Path.write_bytes`, `Path.mkdir` or `Path.unlink` for that root only):
  `emit()` returns True for a written save and False for a refused one, never raising OSError; after a refused
  rename the folder holds the bundle alone and the bundle saved before loads unchanged (the first test, red on
  0.2.8265); a refused save keeps its payloads for the next save; the rename retry (`RETRY_REFUSED_RENAME`, on
  for Windows only, set both ways here) retries until allowed and gives up after `REPLACE_ATTEMPTS`; the first
  refused save of a bundle logs one WARNING naming it and `with_system_caching_enabled(False)`; each writer
  saves through its own temp file (`<bundle>.<pid>.<thread id>.tmp`); a refused temp write leaves the bundle as
  it was and a refused folder creates nothing; a temp file that cannot be removed is logged, not raised
- UnresolvedInputError's text (0.2.8281; `test_unresolved_input_error.py`, 7 tests, over stub pools):
  `for_unsupplied` keeps "nothing registered provides it" when nothing does; when the expected class is pooled
  only under a spellframe or a binding name it names each address and the SpellMap that reaches it, keeps the
  override paths and records `hidden_spell_ids`; a method spell of the class's name and a Protocol parameter (a
  contract lookup) give no hidden candidate; a second missing input is still listed; a stale plan still raises
  RuntimeError; a parameter whose default is a SpellMap is named by that SpellMap as written, with no class-lookup
  search (0.2.8303, #329)
- `new_ulid()`'s encoding and per-thread minting (0.2.8320, GitHub #355; 0.2.8326, GitHub #360;
  `test_ulid_factory.py`, 13 tests): with the clock and `os.urandom` pinned and the thread's minting state dropped
  first (the `pin` fixture), the id equals the per-character reference encoding of the clock's low 48 bits above the
  low 5 bits of 16 random bytes, for 2,000 seeded samples and the timestamp's extremes, a clock before 1970 and one
  past 48 bits of milliseconds included (both wrap to the low 48 bits); the all-zero value is 26 zeros and the
  largest is '7' and 25 'Z'; the decoders read back the timestamp and the random bits; a batch drawn from every byte
  value gives each of the 32 characters exactly 128 times; 1,000 ids on one thread ask `os.urandom` four times, for
  4,096 bytes each; four threads alive at once each draw their own batch; `_forget_thread_mint` (the fork hook)
  makes the next mint draw a fresh batch; a forked child never hands out its parent's next suffix (where `os.fork`
  exists; skipped on Windows); ids follow the clock into a new millisecond and back; a failed draw propagates its
  OSError and the next call draws again; unpatched output is 26 encode-alphabet characters, starts 0-7 and sorts by
  time; sixteen threads minting 4,000 ids each get 64,000 valid, distinct ids; `ULID_Factory.new_ulid` is the module
  function. The fixture drops the state again after each pinned test, so no later test on that thread mints from a
  pinned batch. Through 0.2.8325 the file held 6 tests of the pair encoding alone (10 random bytes read as one
  number, eight threads of 2,000 ids). The eight `Pack`/`Package` modules of tests/unit/melder/utilities/helpers/
  left with their module (0.2.8321, GitHub #353); none of them was catalogued here
- the duplicate spell-ID guard's typed error (0.2.8324, GitHub #356; `test_spell_id_collision_error.py`, 5 tests): a
  `RuntimeError` subclass carrying the colliding `spell_id`; `already_registered` writes the guard's text through
  0.2.8323 byte for byte; construction is keyword-only; the package root exports it and `__all__` lists it
- a root teardown's gate primitives (0.2.8331, C10 of GitHub #209; written failing first): in
  `test_creation_gate.py`, `close_terminally` refuses a new admission at once, without waiting, and keeps the tickets
  already held, and it wakes a parked admission with the refusal; in `test_creation_gate_controller.py`,
  `close_for_teardown` closes the lineage's gates and the named index gates only, skips an unknown id, waits for
  work already inside, returns what is still inside at its deadline without raising, and refuses after the
  controller's cleanup
- the LoadGate's admission answer (0.2.8340, C17 of GitHub #209; patch plane_load_claims_2026_12_17; three tests in
  `test_load_gate.py`, 27 in the file, written failing first - #209 note 7873057813): `admits_calling_thread()` is
  False on the calling thread and on another while the gate is open; during a span it is True for the holder and
  for a worker the holder enrolled and False for a foreign thread, without waiting; after `release()` the former
  holder is not admitted, and after `cleanup()` (the None tombstone) it still answers False without raising
- an auto-pruning `WeakConcurrentDict` survives its own collect callbacks (0.2.8343 and 0.2.8344, GitHub #209;
  `test_weak_concurrent_dict.py`, 3 tests written failing first): a prune, `clear()` and `batch_update()` that meet
  an entry removed mid-walk - by a node's cleanup, or by the dict's own collect callback on the same thread -
  complete instead of raising "dictionary changed size during iteration"; `test_concurrent_auto_prune_heavy`
  fails on a churn thread's error
- a node callback's failure is reported, after the container's own work (0.2.8345, GitHub #209; written failing
  first): `test_weak_ref_node_callback_errors.py` (3 tests) - both firing paths run every callback, then raise one
  ExceptionGroup, the GC path's through `sys.unraisablehook`; `test_weak_concurrent_dict_callback_errors.py` (10),
  `test_weak_concurrent_list_callback_errors.py` (11) and `test_weak_concurrent_set_callback_errors.py` (12) - each
  method that fires nodes, given a failing hook, still removes, stores, rebuilds or tears down and cleans every
  node it took out, then raises that node's group or one group holding each failing node's; a set rebuild that
  fails after a hook failure raises both in one group
- auto-pruning containers remove each element exactly once (0.2.8345, GitHub #209; in the list and set modules
  above, written failing first): `del` by index or slice, `remove` - also when the match frees its own element -
  and `clear` on an auto-pruning list, and `remove`, `discard`, `clear` and `batch_update` on an auto-pruning set,
  remove just what they name, run every hook on a live element and clean every node; a set `pop()` of a collected
  member cleans the node; a dict prune makes no whole-map read (the dict module's two counting tests)
Key Files (C1):
- `tests/unit/melder/utilities/synchronization/test_creation_gate.py`
- `tests/unit/melder/utilities/data_structures/weak_data_structures/test_weak_ref_node_callback_errors.py` (0.2.8345)
- `tests/unit/melder/utilities/data_structures/weak_data_structures/test_weak_concurrent_dict_callback_errors.py`
  (0.2.8345)
- `tests/unit/melder/utilities/data_structures/weak_data_structures/test_weak_concurrent_list_callback_errors.py`
  (0.2.8345)
- `tests/unit/melder/utilities/data_structures/weak_data_structures/test_weak_concurrent_set_callback_errors.py`
  (0.2.8345)
- `tests/unit/melder/utilities/synchronization/test_creation_gate_controller.py`
- `tests/unit/melder/utilities/synchronization/test_load_gate.py`
- `tests/unit/melder/utilities/synchronization/test_phase_scheduler.py`
- `tests/unit/melder/utilities/custom_exceptions/test_spellbook_validation_error.py`
- `tests/unit/melder/utilities/helpers/test_signature_reflection.py`
- `tests/unit/melder/utilities/test_caching_system.py`
- `tests/unit/melder/utilities/ai_native_support_tools/test_agent_text_reader.py`
- `tests/unit/melder/utilities/data_structures/test_abstract_elastic_pool_multithreaded.py`
- `tests/unit/melder/utilities/general_base/test_cleanable_cleanup_contexts.py`
- `tests/unit/melder/utilities/custom_exceptions/test_managed_spell_exhausted_error.py` (2026-10-15)
- `tests/unit/melder/utilities/custom_exceptions/test_spellbook_validation_error_preface.py` (2026-10-19)
- `tests/unit/melder/utilities/custom_exceptions/test_spell_id_collision_error.py` (0.2.8324)
- `tests/unit/melder/utilities/test_caching_system_refused_save.py` (refused saves, 2026-10-24)
- `tests/unit/melder/utilities/custom_exceptions/test_unresolved_input_error.py` (hidden candidates, 2026-11-07)
- `tests/unit/melder/utilities/helpers/test_ulid_factory.py` (the pair encoding, 2026-12-06; per-thread minting,
  2026-12-09)

### Subcomponent: Repository Tooling Unit Cluster
Parent Component: Unit Test Suite
Purpose:
- cover tooling that is not `melder`: the CI scripts under `.github/scripts/`, the
  LLM support bundle builder and the architecture-docs tool; each is loaded by path
  (or from its own package) and never boots Melder
- since 2026-11-08, also the lifetime design pages, checked against `melder`'s `Existence` enum: that one test
  imports the enum's module and boots no world
Protects:
- fail-closed CI policy: forged or stage-skipping routes refused, every mandatory
  job required, publication only for the live candidate with a resolved release
  tag, and the runtime guard checking actual free threading
- candidate and source qualification: identical trees across merge SHAs, no fallback
  to an older green run, bounded waits and API reads, immutable uploads
- distribution contents (wheel and sdist members, versions, the PEP 561 marker) and
  reproducible sdist normalization; workflow wiring checked on parsed YAML
- Melder's runtime-dependency pins: every test manifest and the speed manifest pin
  each `[project.dependencies]` name (at its version when it is declared exact), and
  both installed-package probes install the wheel beside the running release's pins
  and run `pip check` before the smoke test
- the release candidate's provenance gate (2026-10-24): the TestPyPI upload by Trusted
  Publishing through the publish action pinned to its commit, `id-token: write` held by that job
  alone in all the workflows and no secret in its steps; `RC / provenance` between the upload and every
  install probe; its five layers - a provenance on TestPyPI (a late 404 retried, a redirect
  refused), the publisher record, Sigstore through the pinned verifier, the signing certificate
  read claim by claim from its DER (Fulcio's .8-.24 exact, this run and publish attempt for a
  file this run uploaded, the legacy .1-.6 agreeing with their successors) and the statement's
  file and sha256 - and the tool, installed from an exact hashed lock, proven every run on a
  recorded genuine attestation and two tampered copies of it; and every `.github/scripts/`
  module importing the standard library only, with its two named exceptions
- the release's provenance (2026-10-25): the PyPI upload by Trusted Publishing - `id-token: write` beside the
  candidate lookup's `actions: read`, the publish action pinned to the release candidate's commit with attestations
  on and no user, password or secret, and the job's run attempt as an output; `id-token: write` held by the two
  upload jobs alone and no workflow naming either retired upload token; `Release / provenance` after the upload, on
  the downloaded build with the release tag and the upload's attempt, keeping its report; the same five layers with
  the release identity - `python-publish.yml` at `refs/tags/<tag>` for a published release or at `refs/heads/prod`
  for a dispatch with no tag, the run's commit, this run and the upload's attempt, the `pypi` environment, every
  claim exact - checked against PyPI's real release attestation of the verifier's own wheel; and the shared layers
  reading their index from a policy (pypi.org, its texts and the entry prefix), the candidate's policy keeping
  TestPyPI
- the LLM bundle builder's deterministic build/check lifecycle and explicit
  opt-in for untracked files; the architecture-docs tool's manifest, link, anchor
  and render-hash checks
- the lifetime design pages (2026-11-08; `test_lifetime_pages_name_every_existence_member.py`, 1 test, 2 cases;
  GitHub #255): `architecture_and_design/02_architecture/ownership_and_lifetimes.md` and
  `architecture_and_design/05_engineering_drawings/README.md` each name every `Existence` member as a code span
  (the bare name would pass vacuously for `unique` and `many`), iterating the live enum, so a member added later
  fails here until both pages describe it; it proves a page names a member, not that it describes it
  correctly, and checks no drawing
- src/melder's typing rules (0.2.8323; `test_source_follows_the_code_rules.py`, 7 tests; GitHub #357): every
  annotation of a parameter, a return or an annotated assignment, quoted or not, spells a union with
  `Optional`/`Union`, no comment holds `type: ignore` and no module imports `annotations` from `__future__`, read with
  `ast` and `tokenize`, nothing imported; four tests first show each detector flags a crafted violation and passes
  clean code, so a broken detector cannot pass the tree vacuously
Key Files (C1):
- `tests/unit/github_workflows/conftest.py`
- `tests/unit/github_workflows/test_ci_policy.py`
- `tests/unit/github_workflows/test_workflow_contracts.py`
- `tests/unit/github_workflows/test_candidate_publication.py`
- `tests/unit/github_workflows/test_candidate_provenance.py`
- `tests/unit/github_workflows/test_release_provenance.py`
- `tests/unit/github_workflows/test_source_qualification.py`
- `tests/unit/github_workflows/test_python_runtime_matrix.py`
- `tests/unit/github_workflows/test_distributions.py`
- `tests/unit/github_workflows/test_checkout_identity.py`
- `tests/unit/github_workflows/test_sdist_normalization.py`
- `tests/unit/llm_support/test_builder.py`
- `tests/unit/architecture_and_design/test_architecture_docs_tool.py`
- `tests/unit/architecture_and_design/test_lifetime_pages_name_every_existence_member.py` (2026-11-08)
- `tests/unit/architecture_and_design/test_source_follows_the_code_rules.py` (0.2.8323)

### Subcomponent: Aether Component Cluster
Parent Component: Component Test Suite
Purpose:
- validate descriptor/ACL/viewer and conduit/dev_ops slices with real objects
Protects:
- the descriptor manager keeping frame, conduit and spell records coherent; one ACL
  container per descriptor creation flow, cleaned on frame detach even without
  managed-frame state; the extended viewer surface matrix
- scope exits (0.2.8203): `with conduit:` disposes (a lesser pooled with its objects disposed, a root torn
  down, the block's error kept), `enter_lesser_conduit`, children-first pool return, finish-then-raise on
  every exit, idempotent soft cleanup (two cleanups, one pool entry), and the SpellSpace lease flag (a kept
  handle refuses meld and purge; a space released or destroyed inside its own block exits cleanly)
- root configuration guards: Aether's sealed spell-id regime refusing another regime once a frame exists
  (0.2.8209), and an active Nexus refusing another configuration until deactivated (0.2.8210)
- the spell-id regime in force (`Aether.process_wide_unique_spell_ids`, 0.2.8213): process-wide on a fresh
  Aether, the installed configuration's value before the first frame, the sealed value after it (frozen
  defaults when no configuration was installed), and the cleaned refusal
- injected dependencies (0.2.8215): a provider bound after conjure and first built as a consumer's dependency
  melds directly afterwards - the instance its scope holds for unique_per_conduit and unique, a new one for
  many - in named and unnamed lessers, on the root, in sibling lessers (isolated), on a root holding a spell
  at conjure, with system caching cold and warm, and through the SpellSpace door; provider-first and
  bind-before-conjure controls
- elastic kernel pools (0.2.8234): a repeat burst of 30 lessers or 30 nested managed spellspaces reuses every
  shell, a burst past 256 keeps 256, the root pool decays to 20 after the settle time with catch-up (fake clock
  through `_time_func`) and stretches again, and prewarming keeps 40 of each
- a `many` belongs to the scope that built it (0.2.8267;
  `test_conduit_component_many_child_belongs_to_the_scope_that_built_it.py`): a slotted holder's disposal-bearing
  `many` child is recorded in the store of the lesser or spellspace that first melded the holder and disposed exactly
  once, when that scope ends, while the holder's owner keeps serving the holder (`unique`, `unique_per_conduit`,
  lineage; nested and override routes); controls for holders built where they live; the opt-in singleton
  specializer builds one child, recorded by the scope that built it
- managed spells through real melds (0.2.8245; `test_conduit_component_managed_spell_quantity.py`): a released
  object is the next meld's; every door of the spell leases from one pool; a `many` holder takes a lease per
  meld and a stored `unique` holder keeps its own; limited_quantity refuses until a release, and a queue meld
  is served by one or raises at its timeout; a failed holder gives its lease back; overrides remove the site or
  build a fresh object; an elastic trim disposes the object with its recorded child; the activation hooks run on
  every lease; `managed_spell_meld` releases through its `with` (also when the block raises), once without it,
  and refuses another existence; lessers and spellspaces lease from the root's pool; root teardown disposes
  what is idle and leaves objects out; a dynamic root reads its pool per creation.
  `test_conduit_component_purge.py` pins a managed purge: 0, before any lock, the pool kept
- non-resolvable definitions and the Book flag (0.2.8247; `test_non_resolvable_validation_flag_component.py`, 9
  tests): automatic and dynamic worlds holding a Protocol definition keep the Book flag down, so later melds skip
  the validation gate while a meld of the definition is still refused; an override consumer of a definition melds
  without the gate; a notch to a definition and back moves the flag; an index-linked borrower revalidates the
  version it gets back after a repeat notch; a transferred definition keeps the exclusion on its new owner and a
  rolled-back transfer on its source; a contract consumer beside a definition still follows its lender's notch;
  and four threads melding while 40 notches flip the lineage never build the definition (a lookup that lands
  inside a notch's swap may raise the pre-existing KeyError, which the test accepts). Every flag check asserts
  that the registry's published set agrees with the lineage's flag
- a meld by SpellIndex id (0.2.8317, #346; `test_conduit_component_meld_by_spell_index_id.py`, 17 tests, 23 cases):
  `Conduit.meld`, `SpellSpace.meld` and `managed_spell_meld` with `spell_index_id=` build what the index's selected
  spell_id builds, automatic and dynamic, and follow a notch there and back (a version's own object comes back); a
  borrower melds the lender's index by its id (the lender builds the notched version first, as written around
  C9 of #209; a borrower melding first is pinned by `test_conduit_component_borrower_melds_lender_notched_version.py`,
  below, since 0.2.8333); each door
  refuses another selector (five) and a non-str id, and an unknown id and an index holding only parked versions
  raise KeyErrors naming them; a meld of a parked spell_id, own or borrowed, names its index while an unknown one
  keeps its text; and the Book's index-id map equals `_spells`' key ids after a late bind, `cleanup_spell`, a
  refused late bind, the two index moves, a transfer and teardown.
- purge and the live-creation probes by spell_id (0.2.8269;
  `test_conduit_component_probe_and_purge_reach_every_version.py`, 24 tests, 37 cases): a version a notch parked is
  probed and purged by its spell_id in the store its existence selects - `unique`, `many`, `unique_per_conduit`,
  lineage - and a notch back after its purge builds a fresh object; a parked version never built probes False and
  purges 0; a parked `many` is disposed newest first while the active version's stay; a lesser purges only its own
  entries, the lineage root alone a parked lineage version, and a lesser is refused a parked `unique`; a spellspace
  purges its entries of a parked version while the conduit still refuses a spellspace lifetime; the elected leader
  alone purges a parked cluster version; a parked managed version reports its own pool and purges nothing; a parked
  existing object is live and purge retires nothing; a borrower reaches its parked copy of a `unique` (a grant, an
  index link) and purges its own `many` entries of one; unknown, disposed and foreign spell_ids still raise the
  KeyError; the meld doors stay active-only; a spell_id purge still needs `purge_all=True`; an instance of a parked
  version resolves through its address; a `unique` version with no owner store is refused with a RuntimeError; a
  split version and a transfer's moved versions are reached where they live; other selectors still name the active
  version; a Spell object is not a selector; versions staged before conjure are reached like those staged after
- a rebind while the removed definition's objects are still alive (2026-10-25;
  `test_conduit_component_rebind_while_old_objects_are_alive.py`, 6 tests, 10 cases): a `many` spell cleaned up
  and bound again under other disposal names has its new objects disposed with their own methods, at the root's
  teardown and at a lesser's pool return, and a held `unique` or `unique_per_conduit` spell bound again as `many`
  melds a new object that its scope disposes with its own list - the two gaps of
  STORY-2026-10-18-revalidate_on_binding_change it held as strict xfails until 0.2.8274, when the store began
  filing each binding apart and the markers came off; controls: the same list both times, a first or a second
  binding without disposal names, and a slotted definition never melded. Its `Svc` records the disposal methods
  Melder runs on it and holds no class-level state: the spell_id digests class-level values and closure cells,
  and the cases need the rebind to keep its spell_id
- a store files each binding apart (0.2.8274; `test_conduit_component_store_slots_by_binding.py`, 9 tests, 14
  cases, on dynamic roots): a `many` rebound as `unique` or `unique_per_conduit` melds a new object, never the old
  list (S3, S4); a `unique` rebound under other disposal names melds one new object, by address and by spell_id,
  and each object is disposed with its own list (S5), while a rebind under the same binding meets its slot (the
  2026-10-03 rule); a slotted class with its own `append` rebound as `many` is never appended to (S2's silent
  form); purge after a rebind retires every binding's objects, counts them all and disposes each with its own
  methods (S6, S7); `has_live_creation` and `describe_live_creation_status` count every binding's objects,
  before and after the new binding builds (S8, S9); `meld_existing_spell` answers for the asking binding - "not
  live" until it builds, while the probe counts the old object; an ownership transfer moves both bindings'
  objects, which the target counts and purges, each disposed with its own list
- a refused creation-cache save does not fail the meld that triggered it (0.2.8266;
  `test_conduit_component_refused_cache_save_does_not_fail_meld.py`, 5 tests, 8 cases): with the save refused
  at its rename or its temp write - `_FailingCacheSaves` wraps `os.replace` and `Path.write_bytes` for
  `.meldercache` files in the test's own frame folder - a late spell's first meld returns its object and a
  second the same `unique` (probe case A); while every save fails, a late spell's first meld and warm melds of
  a spell built before still return (B); an automatic conjure whose save fails returns its root, and its first
  melds one object (C); a limited_quantity pool of one gives its lease back through a refused save and leases
  the released object again (D); a spellspace meld returns its object; each test proves its fault fired. Where
  the refusal is tolerated, how it is logged and whether it is retried are the unit clusters' to pin
- a waiting consumer and its late twin give one answer (0.2.8281;
  `test_conduit_component_waiting_consumer_wakes_for_its_provider.py`, 14 tests, 23 cases, the S1 matrix's
  cells, each world proven before its assertion by a late twin bound after the event): a class, string or list
  consumer waiting since conjure picks up an English bound bare - by bind, by a contract grant, or as the real
  provider beside an override-only definition (A1, A4, A6, A7, B1, B4, B5, F1, G1); once English is filed under
  the category "langs" or the Protocol `Greeter` - by bind, by a notch in or by a grant - the class and string
  consumers are refused with HIDDEN_PROVIDER, the waiting one at its next meld with an override as without and
  its twin at its bind (A2, A3, A5, A8, A9, I2, G2, G3), `list[English]` gathers nothing (B2, B3, C4) and F2's
  definition stays the only match, while the frame's own consumer wakes; a notch of the framed index to another
  class releases the refused consumer into an unresolved input, the notch back refuses it again and a
  same-named version keeps it refused (C1, C2; since 0.2.8316 the consumer's late bind beside English is refused
  and undone, #330, so C1 and C2 bind it while French is active and refuse it at the notch back before the notch
  away releases it); a borrowed English is named by its address as an owned one is.
  Preconditions raise RuntimeError through `_given`, never AssertionError
- another thread's meld inside an open late-bind window is refused (0.2.8316, #330;
  `test_conduit_component_meld_refuses_open_late_bind.py`, 4 tests, each in a fresh Aether; the second thread is
  started and joined inside the window with a bound; written failing first - 3 failed and the binding thread's own
  meld passed on 0.2.8315): its meld of the late-bound spell raises MeldExecutionError naming the spell and
  builds after the commit; its meld of a consumer whose recompiled plan reaches the spell (`list[Greeter]`) is
  refused the same way and builds with every greeter after the commit; it is refused also after the binding
  thread melded the spell inside the window (the Book flag's pin; with the pin removed, only this test fails); the
  binding thread's own meld builds
- the mediator plane as a real slice (`test_aetheric_mediator_component.py`, 15 tests; two assertions follow the
  0.2.8277 values since 2026-11-08): the plane imports nothing from `melder.aether` outside itself and only
  `melder.utilities.general_base.cleanable` from the rest of Melder, read by `ast`; no plain `Lock` in its source
  or in any test file that imports it (more than 25 files); its scope-key prefixes and the frame plane's are
  disjoint; disjoint frame loads coexist under world INTENT while a whole-world load is refused with the
  lowercase `wait_timeout` code; same-frame contention, same-thread joins, commit facts stamped with the
  lowercase wire token before release, LEAVE_BROKEN keeping its residue without running inverses, UNWIND running
  them in reverse, the seeded AGENT_REPAIR family, sixteen threads over four frames draining the plane, and an
  idempotent cleanup
- the mediator plane under threads (`test_aetheric_mediator_concurrency_component.py`, 13 tests; changed
  2026-11-08): a world-EXCLUSIVE control that must serialise; eight disjoint frames meeting at a barrier while
  every claim is held; all eight families racing with no claim left; participant rows never torn - the detector
  decodes the row's lowercase token since 2026-11-08, where it had called every whole ACTIVE row torn - and,
  joined 2026-11-08, never carrying two commits' fields, four readers against the writers; each checker with a
  single-threaded control; eight subsystems landing with no lost update; a configure racing an activate; two
  planes independent, a fresh plane after a cleaned one empty, eight threads cleaning one plane once. `_run`
  joins every thread within `JOIN_SECONDS` (30 s) and fails on one still alive
- `Conduit.policy` (`test_conduit_component_policy_reader.py`, 9 tests; one assertion follows the 0.2.8277
  StrEnum since 2026-11-08): the read reports the ward - the default, a written policy, the policy kept through a
  refused write, a `Policies` member and never the plain string written; it answers on automatic and lesser
  conduits that refuse the write, round-trips into `set_new_policy` across two conduits and restores, and a
  cleaned conduit refuses it
- the change-control transaction surface on a live frame (`test_transaction_surface_component.py`, 19 tests on a
  real `AethericFrame` and its registry, the Book and conduit objects `MagicMock`s; one assertion follows the
  0.2.8277 values since 2026-11-08): bind never reaches the Book's local hooks; a post-conjure bind plans the
  paired conduit and its cluster; link and cluster-link sessions stage their participants; identity-keyed
  updates extend staged binding and contract keys, or return False with no session; an end with no session
  raises; the registry mirrors each live session by identity and by type and drops it on end, after an
  abort-only end too; `get_active_request` and `describe` report the live request
- two Rift races (0.2.8289, GitHub #274; `test_rift_component_concurrent_attach_and_refresh.py`, 3 tests, 4 cases,
  one thread, each interleaving fixed by nesting rather than timing; `_build_world` builds `default`, a dynamic
  frame with descriptor truth, and one capability Rift): two attaches of `default` keep one `FrameLinkContract`
  and a budget count of 1, which `Nexus.remove_rift` takes to 0 while it cleans that contract (R4); an attach whose
  Rift `remove_rift` cleans inside its reservation raises "Rift has already been cleaned" and leaves no count
  (R4); a refresh overtaken by `remove_rift` right after Nexus built its projection sets, or at its apply's first
  lock entry, raises the same error with every set it was handed cleaned (R5, two cases). Read against the code
  before 0.2.8289, each case fails there - a count of 2, AttributeError for the deleted `_id` and registry, fresh
  sets left uncleaned (see `### Flow: Rift Attach And Refresh Race Stand-Ins`)
- agents and teardown sharing one Rift (0.2.8290-0.2.8291, GitHub #274;
  `test_rift_component_agents_and_teardown_do_not_deadlock.py`, 8 tests; `_build_world` builds `default`, and
  `ledger` when asked, and one capability or codegen Rift attached to `default`). W5, four tests: agent code waits
  on another agent of the room and returns - a `call_target` target joins another agent's `get_target_attribute`, an
  `execute_target_method` method and the patched engine call of `execute_codegen` each join another agent's
  `list_conduit_names`, which keeps the command lock - and a target selected from inside `cleanup_target`'s
  cleanup stays selected. W4, W6 and C3: `Nexus.remove_rift` and an agent finish within the bound - an agent held
  inside a room command its `call_target` target runs (W4), a rebind whose dropped object's weak alias publishes a
  room event (W6), a `link_frame` whose refresh has built its sets (C3) - the removal succeeding, the agent allowed
  to fail with its room gone. R4's residual: an attach that reserves `ledger` and publishes while `remove_rift`
  is held between its registry phase and its teardown raises "Rift has already been cleaned" and leaves no count.
  Each test's docstring names the symptom of the code before its fix - agent code under a lock that never
  returned, a deadlock, a count left (see `### Flow: Rift Agents And Teardown Handshakes`). Changed for the Rift
  gate (0.2.8301; 9 tests): W4, W6 and C3 now assert that the removal waits - it closes the gate, then stays
  waiting while the agent is inside - and that its teardown finds 0 threads inside, the agent's call completing;
  R4's residual drives the attach through the untagged `Rift._create_frame_link`, since a removal now waits for
  the public door; and a new test pins the public door: an attach through `create_frame_link` holds off a removal
  started inside it, publishes, refreshes and returns, and only then is the Rift torn down and the frame's budget
  count given back. Since GitHub #339 (0.2.8315) the `execute_codegen` test takes the payload's `run_id` out - a
  non-empty string - before pinning the rest of the payload exactly
- the Rift gate (0.2.8301, GitHub #274, step 3; `test_rift_component_gate_drains_before_teardown.py`, 13 tests, 23
  cases; `_build_world` builds an enabled Nexus whose drains are bounded by the timeout a test installs, and one
  capability Rift attached to a dynamic `default` frame): `Nexus.remove_rift` waits for an agent inside a
  `call_target` target, a paused `FrameViewer` read and `execute_target_method`, and the call returns its value;
  a newcomer at each of five doors (`_Newcomer.DOORS`: a workstation call, a viewer read, a command, two Rift
  methods) raises RuntimeError at once while a removal waits for an agent inside and while it tears the Rift down;
  a removal that outlasts its drain timeout raises, keeps the Rift registered with its gate closed, and a retry
  after the agent left succeeds; an agent removing its own Rift from inside `call_target` or a command is not
  waited for and its call returns normally; `Nexus.cleanup` waits for an agent inside, and with an agent stuck in
  each of three Rifts it completes after about one shared timeout and logs it at WARNING; a thread inside a
  command passes its own gate - for a nested command or viewer read - while an ACL refresh drains it and while a
  removal closes it; and an ACL refresh does not swap a projection under a paused viewer read (V1). Docstrings
  name each symptom of the code before the gate (see `### Flow: Rift Gate Drain Handshakes`)
- a lesser torn down for good leaves its parent's registry (0.2.8319, GitHub #354;
  `test_conduit_component_hard_retired_lesser_leaves_id_lookup.py`, 6 tests, 8 cases, each in a fresh Aether;
  written failing first on 0.2.8318): after `permanent_cleanup()` the lesser is cleaned, gone from its root's
  `_lesser_conduits` and refused by `Aether.get_conduit_by_id` with the not-found ValueError naming it, automatic
  and dynamic, while a sibling and the root are still found; a lesser returned with `cleanup()` is not found
  either (the control); a hard-retired grandchild leaves its lesser parent, which stays attached and found; five
  retirements leave the root's registry empty; `Conduit.cleanup_lesser_conduits()` cleans every child while each
  detaches itself; and a root's teardown still cleans every attached lesser, a nested one included
- an elastic binding's retention through a real dynamic Book (0.2.8322, GitHub #351;
  `test_conduit_component_managed_elastic_retention.py`, 6 tests, each in a fresh Aether): the five bound settings
  reach the Spell normalized and size the pool the root's store composes, the limit as its ceiling; baseline 1 and
  a settle time of 0 dispose three of a burst of four on release, where the defaults keep all four; `cleanup_spell`
  and `bind` with other settings keep the spell_id and the same pool, re-size it and destroy nothing;
  `bind_inactive` stages a version with its own settings and pool, which a notch makes the one melds lease from;
  and a baseline on a limited_quantity binding is refused with nothing registered
- the Conduit's two doors to the registration question (0.2.8325, GitHub #358;
  `test_conduit_component_ensure_bound_facade.py`, 5 tests, each in a fresh Aether): the root conduit binds once and
  then reports the target registered, and finds one its Spellbook bound before conjure; a lesser refuses
  `ensure_bound` ("Only normal conduits can bind spells.") and answers `check_if_bound` from the Book it shares; a
  posture that refuses transactions after conjure refuses `ensure_bound` before it answers; a cleaned conduit refuses
  both
- the spell-id regime across frames (`test_aether_component_process_wide_spell_id_regime.py`, 5 tests): an
  unconfigured Aether and the process-wide regime refuse a second Book of another frame binding one class at its bind
  (since 0.2.8327, GitHub #361; until then at its conjure), per-frame ids give each frame its own singleton, one frame
  binds, conjures and melds as before, and of eight Books racing to bind one class on frames of their own exactly one
  registers - a strict xfail pinning the racing conjures until 0.2.8327
- a root's teardown and its creation gates (0.2.8331, C10 of GitHub #209;
  `test_conduit_component_root_teardown_gates.py`, 7 tests, each in a fresh Aether; six written failing first on
  0.2.8330): after a root's teardown no gate of its Book's indexes stays registered and each is cleaned, the gate of
  an index only a parked version holds included; a borrower's teardown leaves the lender's index gate registered,
  open and meldable; a meld already inside finishes before the teardown ends; a lesser's meld during the wait is
  refused with RuntimeError "CreationGate is closed.", and so is a borrower's meld of the lender's spell, which
  passes the lender's index gate and none of its conduit gates (added after the change, on the owner's call of
  2026-12-12, and checked against a mutant that closes no index gate: the meld then builds); and a meld held past
  the deadline lets the teardown go ahead after about one second, then raises
- a failed transfer's rollback reports what it could not undo (0.2.8332, C11 of GitHub #209;
  `test_conduit_component_failed_transfer_rollback_reports.py`, 6 tests, each in a fresh Aether; written failing
  first): the owner's index holds one active and three parked versions, the transfer is made to fail right after the
  parked versions moved, and the spell-id registry refuses to move the second of them back; the other parked
  versions and the active one are back in the owner's Book and only that one stays in the target Book; the error
  raised is the original, with one note naming that version, the failed undo step and `cleanup_spell(spell_id=`;
  the `ownership_transfer_failed` incident is critical and lists the step, the version (parked) and the repair,
  which names the target conduit; one ERROR line names the version; the repair, made by the spell_id the incident
  lists, keeps the owner's index alive through the target's teardown and the owner melds on; and a rollback that
  completes adds no note and no ERROR line, its incident at severity error with empty lists and no repair
- `cleanup_spell` by spell_id (0.2.8332, the owner's go of 2026-12-13 with C11 of GitHub #209;
  `test_conduit_component_cleanup_spell_by_spell_id.py`, 7 tests, 8 cases, each in a fresh Aether; written failing
  first): a parked version retired by its spell_id leaves its index with the active version melding; an active sole
  version retired by its spell_id takes its index with it; and both arguments, neither, a spell_id given as `spell`
  (TypeError naming `spell_id=`), a non-str spell_id and an unknown or another Book's spell_id are refused, the
  versions named staying live
- a borrower follows its lender's notch to a version staged after conjure and never melded (0.2.8333, C9 of
  GitHub #209; `test_conduit_component_borrower_melds_lender_notched_version.py`, 3 tests, 6 cases, each in a fresh
  Aether; the five borrower cases written failing first on 0.2.8332): in one dynamic frame with caching off the
  lender binds version 1, conjures and stages version 2 at the same address (`bind_inactive` on the index), and a
  linked borrower root melds version 1; after the lender's `notch_spell` to version 2 an index-link borrower
  (`add_index_to_contract`) builds version 2 at its first meld by spell_id, class, name and index id, and again at
  its next meld; a borrower granted version 1 and the parked version 2 (`add_spell_to_contract`) builds version 2 by
  spell_id; and the lender's own first meld of version 2 builds it as before, the borrower's then too. Each borrower
  case raised RuntimeError "Cannot build CreationContext before spell_codegen_creation exists." before the change
- a meld issued while a notch checks the version it made active waits for the notch (0.2.8334, C15 of GitHub #209;
  `test_conduit_component_notch_check_holds_other_melds.py`, 2 tests, each in fresh singletons; the broken case
  failing first on 0.2.8333): in one dynamic frame with caching off English is bound and active and French (sound)
  and SelfMade (broken once active) are staged after conjure, never compiled; the test patches
  `Spellbook._run_post_conjure_structural_phases` to hold the check of the notched version open on a
  `threading.Event` (`_hold_the_check`), notches on one thread and, once the check has started, melds the same
  version by spell_id on another, which is still waiting half a second later; released, the notch to French returns
  it and the waiting meld builds it ("bonjour") - a guard, unchanged since 0.2.8262 - and the notch to SelfMade
  raises SpellbookValidationError whose first line says it stays active and broken, the index selecting it, while
  the waiting meld raises the report naming SelfMade (on 0.2.8333 the notch was refused and the meld found SelfMade
  parked)
- incidents in a real dynamic frame (0.2.8335, GitHub #372), read through the conduit's private `_list_incidents`
  since 0.2.8338 (GitHub #380): `test_conduit_component_list_incidents.py` (6 tests - a Book's conduit lists its
  incidents open first in opening order, another Book's conduit only its own, a lesser its root's Book, each status
  member filtering alone - `test_each_status_member_filters_alone`, which read
  `test_the_status_filter_takes_a_member_or_its_string_alike` until a status's str form moved to the room's DevOps
  system - records frozen and detached, an automatic frame nothing);
  `test_conduit_component_meld_gate_incidents.py` (6 tests - P3 opens the spell's root and the meld's error names
  it, its incident line ending "(devops_list_incidents in a Nexus capability or codegen room)." since 0.2.8338,
  counts re-detections and resolves `validated` after a fix; P4 names the melded consumer and leaves out one with
  no open reason; a recording failure leaves today's error with a note; the warm meld path makes no incident or
  reason call); `test_conduit_component_validate_resolution_incidents.py` (4 tests - `spell_broken` for the spell
  the run finds broken, only the dependents waiting for a check named, a lesser's check recording its root conduit,
  a passing run after the fix resolving it `validated`)
- owed checks in one call (0.2.8335), through the conduit's private `_validate_pending` since 0.2.8338:
  `test_conduit_component_validate_pending.py` (6 tests) - a batch is checked in one call and its incidents resolve
  `validated`; a broken version converts and one error is raised after the rest are checked, its first line
  beginning "devops_validate_pending:"; `spell_ids` narrows the batch; the full pass clears the case a direct meld
  leaves open (the test writes the notch's root-level mark itself); a notch in its window holds the check until it
  ends; real notches leave owed checks that one call settles
- the DevOps room commands in real Nexus rooms (0.2.8338, GitHub #380; `test_rift_devops_commands_component.py`, 5
  tests, 8 cases, each in fresh utility, Nexus and Aether singletons): one dynamic frame open to Rift rooms (AI-native
  for a codegen room) binds PricingV1 under "pricing", conjures its root and stages PricingV2 with `bind_inactive`; an
  enabled Nexus creates one Rift of the room kind under test, linked to the frame. In a codegen room, after a notch to
  PricingV2 with `validate=False`, `devops_list_incidents` shows the Book's one open `validation_required` incident, its
  summary naming `devops_validate_pending` in a Nexus capability or codegen room (a Nexus codegen room at 0.2.8338), and
  `devops_validate_pending` checks PricingV2, after which the incident is resolved "validated"; through `run_command`
  both answer as the direct calls, and spell ids naming the parked PricingV1 check nothing. In a capability room, after
  the same notch, the read lists the open incident and `devops_validate_pending`, relayed through `run_command`, checks
  PricingV2 and returns its id, after which the incident is resolved and nothing stays open (since 0.2.8339,
  `test_a_capability_room_lists_runs_and_settles_a_notchs_owed_check`; at 0.2.8338
  `test_a_capability_room_lists_incidents_and_refuses_to_run_owed_checks` pinned the command's refusal there, with
  `command_not_supported` and nothing changed); in both rooms a conduit id the frame's command ACL does not enable is
  refused with ValueError; and each capability and codegen room builds one `RiftDevOpsSystem` for its Rift and room ids,
  live until removing the Rift cleans it, while the static room builds none (observed by wrapping
  `RiftDevOpsSystem.__init__`)
- the untyped bind end through a conduit (0.2.8335): `test_conduit_component_untyped_bind_end.py` (3 tests) - an
  untyped `end_transaction()` compiles a sound late bind and clears its marks, raises for a broken one that stays
  bound and broken, and opens its incident and closes the window's reason
- the flag follows the RiskManager's reasons (0.2.8335): `test_validation_flag_reasons_component.py` (3 tests) - a
  notched version's direct meld publishes its root-level verdict and settles the lineage, a gated root-level verdict
  keeps the flag up after a spell-level `valid`, and `validate_resolution()` raises a RiskManager error instead of
  returning
- a first frame Nexus creates seals the caller's spell-id regime (0.2.8336, C13 of GitHub #209;
  `test_aether_component_configuration_collapse_on_first_frame.py`'s
  `test_component_a_first_frame_born_from_nexus_seals_the_callers_choice`, in fresh utility, Nexus and Aether
  singletons; written failing first on 0.2.8335): with per-frame ids configured through `Aether.configure`, a
  first frame created by `Nexus.frame_manager.create_dynamic_frame` leaves per-frame ids in force and the
  configuration frozen, and one class bound in two later frames registers in both (on 0.2.8335 the regime stayed
  process-wide)
- a borrower's refused consumer resolves its granted version once it comes back (0.2.8336, C14 of GitHub #209;
  `test_conduit_component_reactivated_grant_wakes_refused_consumer.py`, 1 test in fresh singletons; written
  failing first on 0.2.8335): in one dynamic frame with caching off the lender binds English under the Greeter
  protocol and stages French on the index after conjure; a linked borrower granted English alone
  (`add_spell_to_contract`) builds its Speaker with English; the lender's notch to French parks the copy and the
  Speaker's meld raises UnresolvedInputError; the notch back to English makes the copy active again and the
  Speaker's next meld builds it with English (on 0.2.8335 it kept raising UnresolvedInputError)
- a frame birth meets the Aetheric Mediator plane and a load's own threads are covered (0.2.8340, C17 of GitHub #209;
  patch plane_load_claims_2026_12_17; `test_aether_component_frame_doors_plane_claims.py`, 7 tests in fresh utility,
  Nexus and Aether singletons; written first - #209 note 7873057813): with `world` held EXCLUSIVE through the plane
  as a checkpoint load holds it (a CHECKPOINT_LOAD under a crystallizer identity, no crystallizer), another
  thread's `_ensure_frame` of an existing frame returns it at once, while its `_ensure_frame` of a new name and its
  `_create_frame` - Nexus's door - wait and create the frame once the claim is released; `_ensure_frame` of an
  existing frame begins no plane transaction and a birth begins one FRAME_CREATE (counted by wrapping
  `Mediator.begin`); `_create_frame` of an existing name raises ValueError ("already exists") at once, even with
  `world` held; `_frame_creation_is_already_admitted` is True for the LoadGate holder, which holds no plane session,
  and for a worker it enrolled, False for a foreign thread and once the span ends; and with `world` held and load
  authority taken, an enrolled worker births a frame at once while a foreign thread's birth waits for the claim.
  Since 0.2.8341 (GitHub #382) the module holds 9 tests: a birth on the thread holding the `world` claim nests under
  that session - its `frame:nested_birth` is held EXCLUSIVE by the crystallizer identity beside its `world`
  EXCLUSIVE while the claim is held, and after the session's end the table is empty and the frame lives (at 0.2.8340
  that thread took no claim); and a birth whose `begin` is refused (`Mediator.begin` patched to raise) cleans its
  one `aether` frame-creation identity and creates nothing (until 0.2.8341 it left the identity uncleaned)
- nested transactions on the plane (0.2.8341, GitHub #382, a story under #209; patch
  aetheric_mediator_nested_transactions_2026_12_19; `test_aetheric_mediator_nested_transactions_component.py`, 9
  tests on a real `Mediator` with a 5 s wait and two test-only strategies - WholeWorld, `world` EXCLUSIVE, on
  CHECKPOINT_LOAD and AGENT_REPAIR, and FrameWork, `world` INTENT plus `frame:<metadata["frame"]>` EXCLUSIVE, on
  INDEX_GRAFT and SUBSYSTEM_CONFIGURE): the same identity's nested call of another type joins its session (the same
  object, depth 2) and its `frame:b` is held by the identity after the nested leave until the session ends; a
  nested call meeting another identity's `frame:b` is refused with RuntimeError in under 1 s, the session keeping
  depth 1 and `frame:b` the other's; one needing `world` EXCLUSIVE over the session's INTENT is refused, the claim
  staying INTENT; `begin(existing_request_id=<a CHECKPOINT_LOAD's>)` by another identity joins the load's session in
  under 1 s and its `frame:a` is held by the load's identity; nesting under the main thread's session from another
  thread raises RuntimeError "owned by thread" and claims nothing; nesting under an ended request raises RuntimeError;
  another identity not nested explicitly opens its own root; `get_active_session()` answers None, then the newest
  open session on the thread, None on another thread, then the older session and None as they end; and, with
  `AdmissionOrchestrator.extend` patched to raise, an explicit nest under a CHECKPOINT_LOAD's session raises that
  error unchanged, the load's depth is back at 1 after it, and the load still ends and leaves the table empty
  (`test_a_nested_call_whose_extension_raises_puts_the_outer_depth_back`, the joiner's depth restore on a raising
  extension, not only on a refusal)
- cleaning up one spell leaves the others of its Book working (0.2.8346, GitHub #384;
  `test_conduit_component_cleanup_spell_leaves_other_spells_working.py`, 3 tests, 5 cases, each in fresh singletons;
  all but the bound-last control failing first on 0.2.8345): in one dynamic frame with caching off Show needs Speaker,
  Speaker needs a Greeter, English provides it and nothing uses Unused; after Unused is cleaned up and English notched
  to EnglishTwo, every meld of Show builds EnglishTwo, with Unused bound first or last, and after a
  `validate_resolution()` too; after English, the only provider, is cleaned up, every meld of Show raises the
  UnresolvedInputError a recheck gives, naming the missing greeter; and Show, flagged by `Spell.invalidate_spell` to
  owe only its plan, rebuilds it after another spell is cleaned up. Until then the first raised
  "RootResolutionBlueprint has already been cleaned.", the second did once and then built the removed English, and the
  third raised "SpellSystemIndex has already been cleaned."
- a check of the whole Book goes through its spells' creation gates (0.2.8347, GitHub #392;
  `test_conduit_component_check_goes_through_the_gates.py`, 11 tests, each in fresh singletons with caching off and a
  limit on every wait; on 0.2.8346 seven fail on the behaviour, two because they set a timer it does not have, and two
  are guards). In one dynamic frame Show needs Speaker, Speaker needs a Greeter and English provides it. A check does
  not return while a meld is held between building Show's context and publishing it, and later melds of Show work; 60
  checks beside another checking thread, beside melds of Show and, through a lesser, of Speaker, and beside a borrowing
  Book's melds and checks, raise nothing on any thread; a check behind a constructor that melds Speaker itself throws
  after about a second naming 'Host' and not 'Speaker', the constructor then finishes and the next check passes; so does
  one behind a rebuild window that does not end, naming 'Show'; a check run by a constructor throws inside it; and a
  spell cleaned up while the check waits at another gate is left out of it. In an automatic frame the check returns the
  recorded state object while a meld is held, and Stage's context is the same object after it. The guards: a check that
  finds Speaker broken leaves Stage meldable, and a `unique` object survives a check
Key Files (C1):
- `tests/component/melder/aether/test_frame_descriptor_manager_component.py`
- `tests/component/melder/aether/test_frame_acl_component.py`
- `tests/component/melder/aether/test_nexus_viewer_extended_surface_component_matrix.py`
- `tests/component/melder/aether/conduit/test_conduit_component_scope_exit_dispose.py`
- `tests/component/melder/aether/conduit/test_spellspace_component_lease_release.py`
- `tests/component/melder/aether/test_aether_sealed_regime_guard_component.py` (sealed regime, 2026-09-30)
- `tests/component/melder/aether/test_nexus_active_reconfiguration_guard_component.py` (active Nexus, 2026-09-30)
- `tests/component/melder/aether/test_aether_spell_id_regime_property_component.py` (regime in force, 2026-09-30)
- `tests/component/melder/aether/conduit/test_conduit_component_injected_provider_direct_meld.py` (2026-09-30)
- `tests/component/melder/aether/conduit/test_kernel_pool_elastic_retention.py` (elastic pools, 2026-10-12)
- `tests/component/melder/aether/conduit/test_conduit_component_many_child_belongs_to_the_scope_that_built_it.py` (2026-10-24)
- `tests/component/melder/aether/conduit/test_conduit_component_managed_spell_quantity.py` (2026-10-15)
- `tests/component/melder/aether/dev_ops/spell_system_states/test_non_resolvable_validation_flag_component.py`
- `tests/component/melder/aether/conduit/test_conduit_component_probe_and_purge_reach_every_version.py` (2026-10-25)
- `tests/component/melder/aether/conduit/test_conduit_component_rebind_while_old_objects_are_alive.py` (2026-10-25)
- `tests/component/melder/aether/conduit/test_conduit_component_store_slots_by_binding.py` (2026-10-25)
- `tests/component/melder/aether/conduit/test_conduit_component_refused_cache_save_does_not_fail_meld.py` (2026-10-24)
- `tests/component/melder/aether/conduit/test_conduit_component_waiting_consumer_wakes_for_its_provider.py`
  (the S1 matrix, 2026-11-07)
- `tests/component/melder/aether/conduit/test_conduit_component_meld_refuses_open_late_bind.py` (2026-11-23)
- `tests/component/melder/aether/conduit/test_conduit_component_meld_by_spell_index_id.py` (2026-11-28)
- `tests/component/melder/aether/aetheric_mediator/test_aetheric_mediator_component.py` (catalogued 2026-11-08)
- `tests/component/melder/aether/aetheric_mediator/test_aetheric_mediator_concurrency_component.py`
  (catalogued 2026-11-08)
- `tests/component/melder/aether/conduit/test_conduit_component_policy_reader.py` (catalogued 2026-11-08)
- `tests/component/melder/aether/dev_ops/change_control_manager/test_transaction_surface_component.py`
  (catalogued 2026-11-08)
- `tests/component/melder/aether/test_rift_component_concurrent_attach_and_refresh.py` (GitHub #274, 2026-11-08)
- `tests/component/melder/aether/test_rift_component_agents_and_teardown_do_not_deadlock.py` (GitHub #274, 2026-11-08)
- `tests/component/melder/aether/test_rift_component_gate_drains_before_teardown.py` (GitHub #274 step 3, 2026-11-09)
- `tests/component/melder/aether/conduit/test_conduit_component_hard_retired_lesser_leaves_id_lookup.py` (#354,
  2026-12-06)
- `tests/component/melder/aether/conduit/test_conduit_component_managed_elastic_retention.py` (#351, 2026-12-06)
- `tests/component/melder/aether/conduit/test_conduit_component_ensure_bound_facade.py` (#358, 0.2.8325)
- `tests/component/melder/aether/test_aether_component_process_wide_spell_id_regime.py` (bind-time refusal, 0.2.8327)
- `tests/component/melder/aether/conduit/test_conduit_component_root_teardown_gates.py` (C10 of #209, 0.2.8331)
- `tests/component/melder/aether/conduit/test_conduit_component_failed_transfer_rollback_reports.py`
  (C11 of #209, 0.2.8332)
- `tests/component/melder/aether/conduit/test_conduit_component_cleanup_spell_by_spell_id.py` (C11 of #209, 0.2.8332)
- `tests/component/melder/aether/conduit/test_conduit_component_borrower_melds_lender_notched_version.py`
  (C9 of #209, 0.2.8333)
- `tests/component/melder/aether/conduit/test_conduit_component_notch_check_holds_other_melds.py`
  (C15 of #209, 0.2.8334)
- `tests/component/melder/aether/conduit/test_conduit_component_list_incidents.py` (#372, 0.2.8335)
- `tests/component/melder/aether/conduit/test_conduit_component_meld_gate_incidents.py` (#372, 0.2.8335)
- `tests/component/melder/aether/conduit/test_conduit_component_validate_resolution_incidents.py` (#372, 0.2.8335)
- `tests/component/melder/aether/conduit/test_conduit_component_validate_pending.py` (#372, 0.2.8335)
- `tests/component/melder/aether/conduit/test_conduit_component_untyped_bind_end.py` (#372, 0.2.8335)
- `tests/component/melder/aether/dev_ops/spell_system_states/test_validation_flag_reasons_component.py` (#372,
  0.2.8335)
- `tests/component/melder/aether/test_aether_component_configuration_collapse_on_first_frame.py`
  (the first-frame seal; its Nexus case, C13 of #209, 0.2.8336)
- `tests/component/melder/aether/conduit/test_conduit_component_reactivated_grant_wakes_refused_consumer.py`
  (C14 of #209, 0.2.8336)
- `tests/component/melder/aether/test_rift_devops_commands_component.py` (the DevOps room commands, #380, 0.2.8338)
- `tests/component/melder/aether/test_aether_component_frame_doors_plane_claims.py` (the frame doors' plane claims,
  C17 of #209, 0.2.8340; the nested birth and the refused birth's identity, #382, 0.2.8341)
- `tests/component/melder/aether/aetheric_mediator/test_aetheric_mediator_nested_transactions_component.py`
  (nested transactions on the plane, #382, 0.2.8341)
- `tests/component/melder/aether/conduit/test_conduit_component_cleanup_spell_leaves_other_spells_working.py`
  (cleaning up one spell, #384, 0.2.8346)
- `tests/component/melder/aether/conduit/test_conduit_component_check_goes_through_the_gates.py`
  (a check of the whole Book behind the creation gates, #392, 0.2.8347)

### Subcomponent: Crystallizer Component Cluster
Parent Component: Component Test Suite
Purpose:
- validate spell-crystal and synthetic-module graph extraction against real
  physical or mixed module graphs
Protects:
- graph extraction (module targets, direct dependencies, kind mapping, paths)
  over real module graphs; the bench cases executing repeatably and leaving
  `sys.modules` and the meta path clean
Key Files (C1):
- `tests/component/melder/crystallizer/test_spell_crystal_component.py`
- `tests/component/melder/crystallizer/test_synthetic_module_component.py`

### Subcomponent: MutationResearch Component Cluster
Parent Component: Component Test Suite
Purpose:
- validate the Aether-owned mutation-research root and placeholder
  mutation-conduit/frame surfaces against live spellbook and conduit state
Protects:
- the Aether-owned root reachable from a real conduit, its default set ready on a
  real Aether, and the configuration/activation matrix
Key Files (C1):
- `tests/component/melder/mutation_research/test_mutation_research_root_component.py`

### Subcomponent: Spellbook Runtime And Binding Component Cluster
Parent Component: Component Test Suite
Purpose:
- validate spellbook runtime/binding/configuration surfaces as small real
  slices, including caching, spell index behavior, conduit-definition posture,
  and spellbook contract/bind behavior
Protects:
- bind metadata, Protocol member enforcement and detailed profiles; configuration
  adoption and refusal against the frame; contracted-spell maps and peer
  collisions; SpellIndex version tracking; cache-gate posture stamps
- the conduit cache bundle rebuilt from each non-full-hit conjure, and spell ids
  that agree across two fresh interpreters
- a dynamic conjure refused by the recorded-world configuration discipline leaving its frame unsettled, and
  the predicted conjure mode agreeing with settlement for every posture and flag (0.2.8211)
- scanned registrations over real Book wiring (0.2.8228): registration callbacks run once per registered
  object before and after conjure, a post-conjure scan carries disposal order and a non-resolvable
  definition into a live world, and a failed scan keeps the registrations made before the failure in all
  five transaction modes
- the structural snapshot's notch event (0.2.8250; `test_spellbook_component_structural_snapshot_parity.py`):
  cold and hydrated worlds still end alike through a notch, now both recording the first meld's
  UnresolvedInputError after a notch to a class `engine: Engine` does not select, and building with Engine
  after the notch back
- contracted-copy removal by spell_id (0.2.8251; `test_spellbook_component_contracts.py`): the removal test now
  names the active copy by its own spell_id and still finds every member id of the live index dropped; it used to
  name a member with no copy and rely on the membership match the fix removed
- the exact lookup by spell_id (0.2.8253; `test_spellbook_component_find_spell_by_spell_id.py`, 10 tests;
  renamed from `test_spellbook_component_find_spell_by_id.py`, never catalogued): `find_spell_by_spell_id`
  answers an active and a parked spell_id with its own Spell, and still does after a notch, an add-to-index
  move and a split to a fresh index; a transfer moves both spell_ids to the target Book; a disposed parked
  version, an unknown spell_id and another Book's spell_id answer None; the lookup never iterates the live
  active-index map, and a parked version disposed mid-lookup returns the Spell it read, borrowed, with the
  next lookup missing
- one object, one spell over real wiring (0.2.8257-0.2.8258; `test_spellbook_component_spell_identity.py`,
  8 tests): the spell_id bind returns is the object's code digest; a class bound another way keeps its
  spell_id and changes its binding hash; a second registration of one object, and a second staging of one
  class, are refused naming its spell_id; an edited class stages beside the old one and melds after a
  notch; `inspect_spell` finds an existing object by its code and data; a spell keeps its binding after
  cleanup; and a binding changed under one spell_id is another world to the creation cache
- the contracts-first order of a disposal (0.2.8261;
  `test_spellbook_component_dispose_spell_releases_contracts_first.py`, 3 tests): `_dispose_spell` runs its
  `release_contracts` hook with the spell_id between the decision and the disposal and never for a refused
  disposal, and a raising hook disposes nothing, clears the in-flight mark and lets a retry complete
- staging keeps the active signature (0.2.8263;
  `test_spellbook_component_staged_version_keeps_active_signature.py`, 6 tests): `bind_inactive` keyed like the
  active version, after conjure and before it, an index move back and a lone parked `cleanup_spell` leave the
  active spell's frame claim, Book route and address melds in place and the signature refused to another Book;
  since 0.2.8273 a staging under another Book's key, or under a key no spell holds, is refused (ValueError: the
  index keeps its first version's binding), that Book's spell keeping its claim and the free key staying
  unclaimed and unrouted, and a version staged under the index's key claims nothing
- an index keeps its first binding (0.2.8273; `test_spellbook_component_index_keeps_its_first_binding.py`, 11
  tests, 17 cases): the index records its first version's binding - a bare class, a category, a Protocol - and
  `bind_inactive` admits a version bound the same way, case aside (a Protocol's binding name in another case, the
  edited class bound bare, a category in another case); another binding name, a renamed class bound bare and the
  other kind of spellframe at the same address are refused with ValueError and nothing registered (a refused
  staging retried under the index's binding succeeds); onto another Book's index the staging raises RuntimeError
  and registers nothing; `add_to_spell_index` refuses a version of another binding and moves nothing; a notch
  keeps the index's address, refuses an address another index of the Book holds (compiled or never compiled) or
  another Book's spell holds with RuntimeError naming the holder and nothing moved, and a split version goes
  active once its address is free
- the notch seam checks its incoming version before anything moves (0.2.8285; GitHub #254;
  `test_spellbook_component_notch_seam_checks_incoming_first.py`, 4 tests, each in a fresh Aether with its own
  dynamic frame and caching off): a notch whose target `cleanup_spell` disposes between the conduit's in-window
  check and the seam - the test wraps `Spellbook._apply_notch` to dispose it there - raises RuntimeError naming
  the disposed spell_id and the version still active; a notch landing while `cleanup_spell` disposes its target,
  driven from the root ward's `_emit_spell_disposed` (after the disposal's decision under the Book lock, before
  the version leaves the Book), is refused as "being disposed by cleanup_spell" and the disposal completes; a
  version parked in another index of the Book, handed to the seam directly as an internal caller would, raises
  naming both indexes and stays parked, selected by its own index; after each refusal the index still selects
  its active version, which holds the frame's address claim and serves a meld by address; a control notch to a
  version staged on the index still moves it
- a late bind whose compile fails stays bound and broken (0.2.8328, #362;
  `test_spellbook_component_failed_late_bind_stays_bound.py`, 11 tests, each in a fresh Aether with its own dynamic
  frame; the refusals are HIDDEN_PROVIDER - `ServiceBuilder` bound after conjure only under a spellframe - and
  SELF_DEPENDENCY; written failing first - 8 failed on 0.2.8327, 3 guards passed): the failed bind keeps the spell
  registered, its error's first line says it is bound but broken before the report, and its meld raises; a retry
  collides and `ensure_bound` answers it found; `cleanup_spell` and a corrected bind succeed, and so does fixing the
  cause with no rebind; a bind block keeps its good spell and names only the broken one; a spell compiled broken in
  its window is reported and stays; another thread's meld is refused while the compile runs and meets the verdict
  after it; a passing late bind melds; an in-window abort compiles nothing; a consumer of the broken spell is
  refused with SpellbookValidationError. It replaces `test_spellbook_component_failed_late_bind_is_undone.py`
  (0.2.8316-0.2.8327), removed with the undo
- one route retires a spell (0.2.8318, #343, items C1-C3 of #209; `test_spellbook_component_spell_cleanup_route.py`,
  21 tests, 35 cases, each in a fresh Aether): after a Book's last spell is retired - through each of the three ways
  in (`Conduit.cleanup_spell`, `Spellbook.cleanup_spell`, a direct `Spell.cleanup()`) for the same frame's check -
  the spell it binds next is refused as a duplicate to another Book of its frame and to a Book of another frame under
  process-wide spell ids, the emptied Book is refused a spell an unconjured Book holds (until 0.2.8327 that Book's
  conjure was refused instead), and a torn-down root leaves no frame entry, emptied or never bound (C1); retiring an
  index's last version by each way in, a post-conjure `bind_inactive`, an index move that empties its source and the
  disposal of a lone parked version leave no creation gate behind (C2); a staged, a
  merged and a split version notched active wait at the closed gate of the index they serve (C3); a direct cleanup
  of an index-linked sole member drops the borrower's copy and its link to the destroyed index, of a granted one the
  grant, and of a parked version disposes it, the borrower keeping the active member, while one of an active member
  with parked siblings raises `cleanup_spell`'s refusal and changes nothing; an automatic frame, before and after
  conjure, and a dynamic one that disables binding (before and after conjure) or transactions after conjure (after
  it) refuse every way in with the posture's text, the spell staying live - and meldable once conjured - until its
  Book or root goes; and a dynamic Book retires an active spell before conjure through the Book's way in or a
  direct cleanup
- the typed collision and the registration question (0.2.8324, GitHub #356;
  `test_spellbook_component_spell_id_collision_and_registered_lookup.py`, 9 tests, 10 cases, each in a fresh Aether):
  `bind` and `bind_inactive` raise `SpellIdCollisionError` with the colliding spell_id and the unchanged text, still a
  RuntimeError; `registered_spell_id` is not None exactly when bind refuses - an active and a parked version, an
  unbound object, a version retired by `cleanup_spell`, another Book from its bind, before and after it conjures
  (until 0.2.8327 only after), and a Book of another frame under both spell-id regimes - registers nothing and refuses
  a cleaned Book
- binding or finding in one step (0.2.8325, GitHub #358; `test_spellbook_component_ensure_bound.py`, 13 tests, 19
  cases, each in a fresh Aether): `ensure_bound` binds a class, a function and an existing object once and then
  reports each registered; it finds a target plain `bind` registered, keeping that binding, a parked version, and a
  spell another conjured Book of the frame registered; it binds again after `cleanup_spell`; it follows the spell-id
  regime across frames, as `process_wide_unique_spell_ids` reads it; a hit runs no registration callback while a bind
  through it runs all three; eight threads racing on one Book, before and after conjure, bind once and all get the
  spell_id; it refuses a posture that refuses binding even for a registered target; a late bind refused at its commit
  is undone and raises from it; it joins a bind window already open; `check_if_bound` agrees with
  `registered_spell_id` case by case; and a cleaned Book refuses the three new calls
- one owner per spell_id, claimed at bind (0.2.8327, GitHub #361; `test_spellbook_component_spell_id_registry.py`,
  11 tests, 15 cases, each in a fresh Aether, written failing first with the GIL off): a second Book is refused an
  object another Book holds before either conjures, and a Book of another frame under process-wide spell ids; under
  per-frame ids two frames each own the object while a second Book within a frame is refused; each frame takes the
  Aether's registry or its own by the regime; two Books racing to bind one fresh object 25 times - in one frame before
  and after conjure, and across frames - leave one owner each time, the registry naming it; two Books racing
  `ensure_bound`, before and after conjure, bind once and find once, never raising; a cleaned Book, a `cleanup_spell`
  and a bind refused after its claim (at the address claim) each leave the object free for another Book; a transfer
  moves the registry entry to the target Book; and another Book's `registered_spell_id`, `check_if_bound` and
  `ensure_bound` see a registration made before conjure
- the duplicate refused at bind, not at conjure (0.2.8327, GitHub #361;
  `test_spellbook_component_spell_id_integrity.py`, 5 tests, rewritten from the retired conjure integrity check): a
  second Book binding one class is refused at its bind in the same frame and in another frame under process-wide spell
  ids, a parked version still reserves its spell_id, the refusal names the spell_id and the remedies, and distinct
  classes in one frame conjure
- one record, reason and set of marks per bind window (0.2.8335, GitHub #372; C16 of #209;
  `test_spellbook_component_bind_window_per_request.py`, 14 tests, threads held at named points by events): a window
  ending while another compiles leaves no late-bind mark behind (the C16 interleaving); one that starts before
  another pops its record touches none of it; one that aborts while another compiles leaves the other to finish its
  own; each window opens its incidents with its own request id; a window whose body aborts compiles nothing and
  leaves no record, mark or reason; a nested bind joins its window - one record, one reason, one end; a window
  before conjure opens no reason and leaves no record; the flag setter stores the RiskManager's value with no pin; an
  untyped end of a late-bind window compiles it and clears everything, raises the broken late bind's error, and one
  whose innermost session is another ends that one as before; a reason that fails to open fails the late bind before
  its mark; the late bind opens its reason before its mark and the maps and its end closes it; and another thread's
  meld is refused until the window ends
- the late bind's and the notch's incidents (0.2.8335; `test_spellbook_component_late_bind_and_notch_incidents.py`,
  16 tests, 1 parametrized): a broken late bind raises as before and opens `spell_broken` with its window id; the
  clean late binds of that window open `validation_required`; a passing late bind opens only `validation_required`,
  which its direct meld resolves; one melded fully inside its window has its incident settled at once; a
  non-resolvable version opens none; a recording failure is a note on a broken late bind's error and an ERROR line
  for a passing one; a broken notch returns its report and opens its root and the dependents it marked; a passing
  notch, and one with no check, open `validation_required` with the change id (the latter's summary saying no check
  ran); a no-op and a reverted notch open nothing; a bad change id is refused before anything moves; a passing notch
  keeps both verdicts gated until its direct meld resolves its incident; `validate_resolution()` leaves the root-level
  mark of a notched non-root and its incident open; and the notch's recording failures, a note on its report or an
  ERROR line
- a RiskManager error reaches a late bind's caller (0.2.8344, GitHub #209;
  `test_spellbook_component_risk_manager_errors_surface.py`, 1 test written failing first): the frame's RiskManager
  failing `register_spell` for the late-bound spell makes the bind raise that error unchanged, the spell stays
  bound and the window has ended
Key Files (C1):
- `tests/component/melder/spellbook/test_spellbook_component_bind.py`
- `tests/component/melder/spellbook/test_spellbook_component_configuration.py`
- `tests/component/melder/spellbook/test_spellbook_component_configuration_core.py`
- `tests/component/melder/spellbook/test_spellbook_component_contracts.py`
- `tests/component/melder/spellbook/test_spellbook_component_spell_index.py`
- `tests/component/melder/spellbook/test_spellbook_component_spellbook.py`
- `tests/component/melder/spellbook/test_spellbook_component_caching_system.py`
- `tests/component/melder/spellbook/test_conjure_cache_restage.py` (bundle rebuilt per non-full-hit conjure, 2026-09-26)
- `tests/component/melder/spellbook/test_spell_id_process_stability.py` (spell ids in two fresh interpreters, 2026-09-26)
- `tests/component/melder/spellbook/test_conjure_refusal_leaves_frame_unsettled_component.py` (refusal before settlement, 2026-09-30)
- `tests/component/melder/spellbook/test_scan_bind_parity_component.py` (scan parity over real wiring, 2026-10-10)
- `tests/component/melder/spellbook/test_spellbook_component_find_spell_by_spell_id.py` (exact lookup, 2026-10-17)
- `tests/component/melder/spellbook/test_spellbook_component_spell_identity.py` (one object, one spell, 2026-10-18)
- `tests/component/melder/spellbook/test_spellbook_component_dispose_spell_releases_contracts_first.py` (2026-10-19)
- `tests/component/melder/spellbook/test_spellbook_component_staged_version_keeps_active_signature.py` (2026-10-19)
- `tests/component/melder/spellbook/test_spellbook_component_index_keeps_its_first_binding.py` (2026-10-25)
- `tests/component/melder/spellbook/test_spellbook_component_notch_seam_checks_incoming_first.py` (2026-11-08)
- `tests/component/melder/spellbook/test_spellbook_component_failed_late_bind_stays_bound.py` (2026-12-10)
- `tests/component/melder/spellbook/test_spellbook_component_spell_cleanup_route.py` (2026-11-30)
- `tests/component/melder/spellbook/test_spellbook_component_spell_id_collision_and_registered_lookup.py` (0.2.8324)
- `tests/component/melder/spellbook/test_spellbook_component_ensure_bound.py` (0.2.8325)
- `tests/component/melder/spellbook/test_spellbook_component_spell_id_registry.py` (0.2.8327)
- `tests/component/melder/spellbook/test_spellbook_component_spell_id_integrity.py` (0.2.8327)
- `tests/component/melder/spellbook/test_spellbook_component_bind_window_per_request.py` (#372, 0.2.8335)
- `tests/component/melder/spellbook/test_spellbook_component_late_bind_and_notch_incidents.py` (#372, 0.2.8335)
- `tests/component/melder/spellbook/test_spellbook_component_risk_manager_errors_surface.py` (0.2.8344)

### Subcomponent: Spellbook Compiler Component Cluster
Parent Component: Component Test Suite
Purpose:
- validate current-surface spell compiler flows and the retained legacy
  `spell_crafter` compatibility subtree through real spellbook/component
  slices and shared compiler helpers
Protects:
- phase 3-7 records through the compiler system and direct structural phases that
  match the system surfaces; real codegen processor and planner outputs;
  generalized-family discovery routing
- key-set plans through real conjures: a supplied dependency and its subtree are
  never built, three of five supplied parts build only the other two, positional
  payloads, collection members, stored shared sites
- the end of a whole-Book run (0.2.8346, GitHub #384; `test_spellbook_component_resolution_run_ends_its_results.py`, 2
  tests, written failing first; Report needs Printer, and Settings is an existing object): conjure's run and
  `validate_resolution()`'s each clean their own index and the existing object's blueprint, which no spell keeps, while
  Report holds the last run's blueprint, live until the root's teardown; a run whose phase 6 raises cleans the same, and
  the next check and meld work
Key Files (C1):
- `tests/component/melder/spellbook/test_spell_compiler_component_system.py`
- `tests/component/melder/spellbook/compiler_test_helpers.py`
- `tests/component/melder/spellbook/spell_compiler_runtime_test_support.py`
- `tests/component/melder/spellbook/spell_compiler/test_spell_codegen_pipeline_component.py`
- `tests/component/melder/spellbook/spell_compiler/test_generalized_cache_creation_component.py`
- `tests/component/melder/spellbook/spell_crafter/system/test_spellbook_component_spell_system.py`
- `tests/component/melder/spellbook/spell_crafter/dag/test_spellbook_component_dag_local_frame.py`
- `tests/component/melder/spellbook/spell_crafter/validation/test_spellbook_component_validation_system.py`
- `tests/component/melder/spellbook/test_spellbook_component_override_key_set_plans.py` (key-set plans, 2026-09-26)
- `tests/component/melder/spellbook/test_spellbook_component_resolution_run_ends_its_results.py` (#384, 0.2.8346)

### Subcomponent: Utilities Component Cluster
Parent Component: Component Test Suite
Purpose:
- validate synchronization pieces composed with real collaborators and the agent
  text reader against the real packaged documents
Protects:
- a creation-gate controller drain waiting for tickets in flight; the load gate
  and phase scheduler composed so a parallel restore runs behind held load
  authority; the scheduler's inter-phase guarantees
- the text reader's line accounting on real documents, not generated fixtures
Key Files (C1):
- `tests/component/melder/utilities/synchronization/test_creation_gate_component.py`
- `tests/component/melder/utilities/synchronization/test_load_gate_scheduler_cohort_component.py`
- `tests/component/melder/utilities/synchronization/test_phase_scheduler_pipeline_component.py`
- `tests/component/melder/utilities/test_agent_text_reader_component.py`

### Subcomponent: Aether Integration Cluster
Parent Component: Integration Runtime Suite
Purpose:
- validate real Nexus projection, viewer matrices, passive ingest, ACL chain,
  and AR integration behavior
Protects:
- exclusive cluster admission (0.2.8265): eight adds of one conduit produce one success and seven
  exclusivity ValueErrors, with member sets, DevOps lookup and shared-root ownership agreeing. The
  natural schedule remains; two forced schedules cover the same cluster and two competing clusters.
  `_MembershipAdmissionGate` counts distinct threads at admission/write boundaries, holding the first
  member write until all eight arrive. Real registration and sharing remain active; setup pre-resolves
  discovery so unrelated lookup locking cannot release the gate. Before the fix all eight adds succeed,
  and the two-cluster case retains two memberships. The coordinator is restored before teardown.
- Rift frame viewers after passive publication; the extended viewer method matrix
  through both Nexus and Rift; the ACL chain provisioned on publish, advanced and
  rolled back after conjure, and removed on frame detach; Aether's conduit lookups over real
  scopes - named lessers by name at any depth, anonymous and nested lessers by id, roots through
  the root-named lookups, returned scopes absent, frame-naming errors and the frame-string TypeError
  (0.2.79 regression for named lessers looking absent from Aether)
- Aether's frame lookups (0.2.8208): on a fresh world no lookup creates a frame or installs or freezes the
  configuration; a Spellbook's frame is found as the same object; the listing follows creation order and is a
  snapshot; a cleaned frame is absent everywhere; the not-found message and its ERROR log line; non-string and
  cleaned-Aether refusals; listing and lookups while other threads create and clean frames; the frame's shared
  configuration (None without sharing, the bound object with it, the one the next Book adopts) and
  `Conduit.spellbook` for roots, lessers, a torn-down root and an upgraded lesser
- what the codegen room's profiles stop around the core and what each does with files (2026-10-10, file
  postures 0.2.8270; a characterization, not protection; 46 tests): an `import melder` statement refused under
  every standard profile but full_access; hybrid refusing import statements of its denied roots; every
  profile's file posture - `open` called to write or read, or only named, refused under safe, hybrid, the
  precision overlay and the engine's default posture for a frame the room holds no projection for, and run
  under permissive and full_access; `io.open`, `os.open` and pathlib writes following each profile's import
  list, so only permissive and full_access run them - with `test_safe_profile_refuses_writing_files`, the
  strict xfail for this gap (D-10) until 0.2.8270, passing; and one known gap held as its profiles' documented
  contract under strict xfail, `__import__` loading roots the hybrid profile and the precision overlay deny
- a capability room's lookups by spell_id (0.2.8253;
  `test_rift_spell_id_lookups_return_that_spell_integration.py`, 4 tests): in a dynamic frame open to Rift
  rooms, with PricingV1 active and PricingV2 parked on one index, the room answers PricingV1 by its spell_id,
  its source id and its index with the same Spell; after a notch it answers PricingV2 by all three; and before
  and after the notch it refuses the parked version's spell_id and source id ("was not found in frame
  'default'") rather than answering the active one
- change control through real Books and roots (`test_aether_integration_change_control_transactions.py`, 36
  tests, 46 cases; a transfer session's type reads TRANSFER_OWNERSHIP since 2026-11-08 while a cluster-link
  session's reads `cluster_link`): bind and link transactions open their embargo scopes and clear them at end,
  and a staged update extends them; disabled change control lets overlapping roots in; scope hashes never gate
  admission; disjoint scopes admit across threads while a shared key times the others out, or serialises three
  roots in wake order, across transaction families too; the registry mirrors bind, link, transfer and
  cluster-link sessions and clears them on end and on abort; contracts, severing, transfers, cluster joins,
  share refreshes and removals keep the link, lineage and membership mirrors right; every frame disable flag
  refuses its entry with nothing mirrored; a transfer with incomplete metadata is refused
- the change records of a real frame (0.2.8335, GitHub #372; `test_aether_integration_change_records.py`, 3 tests): a
  dynamic frame's changes - three binds, the conjure, a bind window with two late binds, a parked version's bind, a
  notch with a reason (its `why`, its conduit initiator), a notch rolled back inside its window (`aborted`) and a
  `cleanup_spell` (an `op-` id) - leave one record each, in order, while its checks (a meld, `validate_resolution()`,
  `_validate_pending(None)`, the check behind the `devops_validate_pending` room command since 0.2.8338, which read
  `validate_pending()` until then) leave none; an automatic frame records only its binds and its conjure; and three
  hundred changes keep the last 256
Key Files (C1):
- `tests/integration/melder/aether/test_nexus_frame_surface_projection_integration.py`
- `tests/integration/melder/aether/test_aether_integration_cluster_transactions_concurrency.py`
- `tests/integration/melder/aether/test_nexus_viewer_extended_surface_integration_matrix.py`
- `tests/integration/melder/aether/test_frame_acl_chain_integration.py`
- `tests/integration/melder/aether/test_aether_named_lesser_lookup.py`
- `tests/integration/melder/aether/test_aether_frame_lookups.py` (frame lookups and read accessors, 2026-09-29)
- `tests/integration/melder/aether/test_codegen_core_boundary_integration.py` (characterization, 2026-10-10;
  file postures, 2026-10-25; dynamic import gate, 2026-10-25)
- `tests/integration/melder/aether/test_codegen_materialize_boundary_integration.py` (D-20, 2026-10-25)
- `tests/integration/melder/aether/test_codegen_room_agent_contract_integration.py` (GitHub #337, 2026-11-21): in a
  real safe-profile room, code binding names through `except ... as`, match patterns and a type parameter validates
  and executes and returns its `result`; a name nothing binds is still refused; `print` comes back under `output` with
  stdout untouched, also beside a runtime error; a room with `with_codegen_output_limit(10)` cuts it with the
  truncation line; a room with capture off prints to stdout and has no `output` key; a silent run's payload is
  exactly `accepted`, `frame_name`, its `run_id` (since GitHub #339) and `result` (7 tests, 10 cases). GitHub #339
  (2026-11-22) adds each of its acceptance criteria in the same room (18 tests, 28 cases; the file holds 25 tests,
  38 cases): `run_command` refusing a missing argument with the exact payload and message, naming unknown and
  missing arguments (3 cases), refusing six names outside the list - `cleanup`, a private method, a public method
  outside it, `run_command`, `tool_definitions`, `list_supported_command_methods` - with the room left live, returning
  what the direct call returns (the same conduit object; `execute_codegen` on the default frame), never catching
  what the command raises, and raising TypeError for arguments that are not a name mapping (2 cases);
  `describe_commands` covering the list with each docstring's first line; `describe_command("execute_codegen")`'s
  exact help, its docstring naming the run and location keys, the default frame and the workstation;
  `research_heads`' help naming the newest recorded version and `research_residency`; an unknown name refused; one
  JSON-serializable tool schema per command whose `required`, properties and `additionalProperties` match its
  signature, using only the keywords the catalog emits; `frame_name` optional on the three codegen commands, and an
  omitted one raising "Rift has no default runtime frame." in a room without a default (3 cases); `run_id` on
  accepted, refused and failed payloads, a location only on the failure; a bare `assert`'s line, text and run; a
  failure inside a function an earlier run left on the workstation reporting that run's line; a failure inside
  melder code located at the calling room line; and the kept sources gone after `Nexus.remove_rift`
- `tests/integration/melder/aether/test_room_command_line_integration.py` (GitHub #339, 2026-11-22): in real static
  and capability rooms (4 tests, 8 cases), each room's list starts with `link_frame` and `get_nexus_frame` and ends
  with the two help commands, without `run_command` or `tool_definitions`, and `describe_commands()` covers it;
  `run_command` round-trips `get_nexus_frame` (the same conduit) and `describe_command`; `cleanup` is refused with
  the supported commands and the room stays live; and there is one tool definition per listed command,
  `execute_target_method` alone allowing additional properties
- `tests/integration/melder/aether/rift/test_rift_spell_id_lookups_return_that_spell_integration.py` (2026-10-17)
- `tests/integration/melder/aether/test_aether_integration_change_control_transactions.py` (catalogued 2026-11-08)
- `tests/integration/melder/aether/test_aether_integration_change_records.py` (#372, 0.2.8335)

### Subcomponent: Crystallizer Integration Cluster
Parent Component: Integration Runtime Suite
Purpose:
- validate real bound-spell crystallization and synthetic-module import
  behavior across hosted crystallizer integration cases
Protects:
- crystallization of really bound spells (root module name and kind, targets,
  direct dependencies, describe snapshot) and the synthetic-module cases through
  the hosted crystallizer
- restores into live worlds: a world whose first frame sealed the Aether regime (0.2.8209), and a live active
  Nexus replaced by the recorded policy through deactivate-first, recorded "disabled" included (0.2.8210)
- per-frame spell worlds (0.2.8213-0.2.8214): the Aether twin recording the regime through configuration
  activation and the utility re-emission; one class bound in two frames restoring both tenants under per-frame
  ids; distinct classes restoring per-frame; a process-wide world keeping bare custody keys; a process-wide host
  refusing a same-class per-frame record; removal in one frame keeping the other frame's custody
- recorded installed-package leaves staying readable (2026-10-10): with descent off a site-package leaf is
  recorded unwalked, `MutationResearch.source_view` and a safe-profile codegen room's `research_source` read
  its text from the live disk, its unwalked interior answers `unknown_module`, and an edit after recording
  reads back with no drift verdict while the fingerprinted project module reports drift
- managed options through a record (0.2.8242; `test_managed_spell_options_record_integration.py`): the crystal
  records the active and the parked versions' options; a restore rebinds both with their options and spell
  ids, and a spell-index graft into a Book in another frame carries both members' options; the parked version
  differs in its disposal methods, because settings alone make the same spell (0.2.8254). Since 0.2.8322 (record
  5.1.0, GitHub #351; three more tests, 6 in the file): an elastic spell bound with its five retention settings
  records all nine options, and a restore after a restart and a spell-index graft into a Book in another frame
  rebind it with them, its rebuilt pool describing those settings (baseline 4, ceiling 64, stretch 25, settle 30 s,
  decay 50% per 5 s)
- disposal order through a record (`test_ordered_disposal_replay.py`, 6 tests, 23 cases): the crystal and
  its JSON keep each member's order, a cached restore keeps the order and the real cleanup, a graft keeps
  the members under the receiving Book's order, and a restore under another receiving policy keeps every
  spell_id and the exact selected member, reports each binding it rebuilt in `binding_changes` (0.2.8258)
  and regrants contract details; a merge does not adopt a skipped resident's selection
- a graft's merge keeps its target's binding (0.2.8273; `test_graft_merge_keeps_the_target_binding_integration.py`,
  4 tests, 6 cases): members recorded under the target's binding - the same Protocol and binding name, the case
  aside - park onto the target, and a notch to one moves the target's address to it; a member recorded under
  another binding name, or under a category spelled like the Protocol, is not parked but filed as the shortfall
  `member_binding_differs_from_merge_target` naming both bindings and the remedy, with nothing registered, so a
  graft of the same record without `merge_into_index` then gives the members an index of their own at their
  recorded binding; and a recorded selection refused for its binding is not adopted
  (`recorded_selection_not_grafted_not_adopted`), the target keeping its own
- a graft never puts a second spell at an address its host frame serves (0.2.8279;
  `test_graft_refuses_an_address_the_host_frame_serves_integration.py`, 1 test, 5 cases, one per address shape):
  X is recorded in a finalized source frame torn down before the graft and the host Book serves the address with
  its own Y; `graft_index` raises the frame claim's RuntimeError naming the address and Y, registers nothing of
  X, and Y keeps the claim and the meld by address. It borrows the restore module's world reset, cache root and
  activation helper
- record lifecycle seams on the real runtime (`test_crystallizer_lifecycle_integration.py`, 8 tests; the
  terminal state reads CLEANED since 2026-11-08): a bind's crystal captures its bind facts; `bind_inactive`
  stages custody in the inactive location and a notch moves it both ways; Nexus and MutationResearch flip the
  recorded state through enabled, disabled and CLEANED with their twins kept; a MutationResearch composition
  survives in the record and rebuilds in a reborn root; a frame's cleanup evicts the frame and its subtree
- a load holds its Aetheric Mediator claim for its span (0.2.8340, C17 of GitHub #209; patch
  plane_load_claims_2026_12_17; `test_load_plane_claims_integration.py`, 9 tests in fresh Aether, Nexus and
  Crystallizer singletons with a per-test cache root; written first - #209 note 7873057813). Each load but one runs
  on its own thread and is paused right after load authority by wrapping `CrystalLoaderSystem._enroll_restore_cohort`,
  which runs after both claims: a checkpoint load holds `world` EXCLUSIVE for a crystallizer holder and no scope
  after it; another thread's `_ensure_frame` of a new name and `_create_frame` wait while no frame exists, then
  create their frames; a per-frame-id record binding one class in two frames loads complete although another thread
  births a frame during it - the birth waits and the load installs per-frame ids (the regime race of #209); Nexus's
  `create_dynamic_frame` of a recorded frame waits, then raises ValueError ("already exists"), the frame keeping the
  recorded posture (AI-native, rift and caching off) and only the restored root; a live frame of a recorded name
  frozen under another posture keeps it and the report carries `live_frame_posture_kept_recorded_posture_skipped`
  (that load unpaused); a load failing at `aether_configuration` (a per-frame record on a process-wide host)
  releases its claim, the waiting birth proceeds and no scope stays held; a formation restored into a target frame
  claims `frame:<target>` EXCLUSIVE - a create of the target waits, then meets "already exists", while an unrelated
  frame is created during the load - and one with no target claims `world` EXCLUSIVE, a birth of any frame waiting;
  and a nested load on the loading thread is refused by the LoadGate ("already held") with the outer `world` claim
  still held and the outer load complete
Key Files (C1):
- `tests/integration/melder/crystallizer/test_spell_crystal_integration.py`
- `tests/integration/melder/crystallizer/test_synthetic_module_integration.py`
- `tests/integration/melder/crystallizer/test_restore_sealed_aether_regime_integration.py` (2026-09-30)
- `tests/integration/melder/crystallizer/test_restore_over_active_nexus_integration.py` (2026-09-30)
- `tests/integration/melder/crystallizer/test_crystallizer_aether_twin_integration.py` (2026-09-30)
- `tests/integration/melder/crystallizer/test_restore_per_frame_spell_worlds_integration.py` (2026-09-30)
- `tests/integration/melder/crystallizer/test_recorded_leaf_source_read_integration.py` (leaf source reads, 2026-10-10)
- `tests/integration/melder/crystallizer/test_managed_spell_options_record_integration.py` (2026-10-15)
- `tests/integration/melder/crystallizer/test_ordered_disposal_replay.py` (receiving policy, 2026-10-18)
- `tests/integration/melder/crystallizer/test_graft_merge_keeps_the_target_binding_integration.py` (2026-10-25)
- `tests/integration/melder/crystallizer/test_graft_refuses_an_address_the_host_frame_serves_integration.py`
  (2026-11-07)
- `tests/integration/melder/crystallizer/test_crystallizer_lifecycle_integration.py` (catalogued 2026-11-08)
- `tests/integration/melder/crystallizer/test_load_plane_claims_integration.py` (the loads' plane claims, C17 of #209,
  0.2.8340)

### Subcomponent: MutationResearch Integration Cluster
Parent Component: Integration Runtime Suite
Purpose:
- validate shared Aether-owned mutation-research behavior and live frame
  service wiring across dynamic integration frames
Protects:
- one Aether-owned root shared across frames and returned by dynamic conduits;
  bound spell ids registering into the default set; dynamic binds auto-declaring
  research; the residency view joining live runtime; research lines surviving a
  composition round trip
- a research lane is not a runtime fork (2026-10-10): a lane anchored at a running spell starts empty and
  names its anchor, a version registered into it is research only, and the running spell's lane, `active`
  residency and meld result do not move
Key Files (C1):
- `tests/integration/melder/mutation_research/test_mutation_research_root_integration.py`
- `tests/integration/melder/mutation_research/test_research_lane_runtime_isolation_integration.py` (2026-10-10)

### Subcomponent: Spellbook Integration Cluster
Parent Component: Integration Runtime Suite
Purpose:
- validate end-to-end spellbook runtime behavior plus current-surface compiler
  integration flows across binding, resolution, existence, contracts, hooks,
  public API, scan-bind, and compiler-system execution
Protects:
- configuration shared and locked across named frames; conjure registration and
  cleanup; scan-bind order and refusals (re-exports, duplicates, rescans); meld by
  id, name, class, Protocol or string spellframe, forward-reference type hints and
  collection DI; read-only public mappings; compiler phases followed by a meld
- qualified same-named classes (2026-09-28): real conjure and repeated meld by id/address return the
  exact registered types in automatic and dynamic frames. Discoverable twins permit conjure but
  retain direct-meld refusal; genuine case-normalized address conflicts still fail at bind.
  Contracted validation tests verify independent owner/borrower bindings and validity after unlink.
- managed bind options through a real Book (0.2.8242; `test_managed_bind_options_integration.py`): the options
  on the Spell, not in its metadata; one class bound unique and managed gets two ids, and managed with a limit
  the managed one's id (0.2.8254; it was a third); a refused binding (an option on `unique`, a managed function)
  registers nothing; a root's `bind` and `bind_inactive` forward the options (the parked version differing in its
  disposal methods); SpellBinder ends in the same Spell
- versions staged before conjure (0.2.8248; `test_spellbook_integration_parked_before_conjure.py`): in a dynamic
  world a version staged with `bind_inactive` before conjure melds after a notch exactly as one staged after it,
  for unique, unique_per_conduit, many, managed_spell_quantity, an existing object and a function; before its
  notch neither is meldable by id (KeyError); a staged existing object is not registered in the store; a managed
  version staged before conjure has its pool (count 0) and its registry entry from conjure on and leases from it
  after the notch, `with` giving the object back. The creation cache's generation history ends at 24
  (`test_cache_schema_version_integration.py`: generation 24 is admitted, 1-23 load cold; 22 joined at 0.2.8254,
  23 - the binding manifest's keys - at 0.2.8258, 24 - an index keeps its first binding - at 0.2.8273)
- one spell_id, three binding hashes (0.2.8258; `test_managed_bind_options_integration.py`): one managed
  class bound three ways keeps one spell_id - its code - and each binding has its own binding hash, because
  the existence and the settings are the binding; a refused binding leaves the Book unchanged
- the public notch target (0.2.8249; `test_notch_spell_by_id_integration.py`, 10 tests): in a dynamic world a
  notch by the spell_id `bind_inactive` returned promotes a version staged after conjure and one staged before it,
  the next meld builds it and the call returns it; a notch back by spell_id restores the first version with both
  members kept; the active spell_id is a no-op; a parked version of another index (by spell_id and by object),
  another index's active version, another Book's version and an unknown spell_id are refused with ValueError while
  both indexes keep their selection, members and melds; an index-linked borrower melds the version notched in by
  spell_id
- the index moves by spell_id (0.2.8249, the owner's extension; `test_index_moves_by_spell_id_integration.py`, 11
  tests): in a dynamic world `remove_from_spell_index(spell_id=...)` splits a parked spell into a fresh index of
  its own while the source keeps its active spell, and `add_to_spell_index(spell_id=...)` moves it back onto the
  source, where a notch to it melds it - an index bound another way refuses it with ValueError and nothing moves
  (0.2.8273); an unknown spell_id, another Book's spell_id, both and neither are refused
  with ValueError, and an active spell's spell_id with the Book's RuntimeError, each leaving both indexes'
  selection, members and melds intact
- one version, one copy (0.2.8251; `test_spell_index_meld_and_contract_lifecycle.py`, 3 tests): after the owner
  notches a linked index to a version staged on it, `remove_index_from_contract` removes both members' copies and
  untracks the index whichever member it visits first (the order fixed through `SpellIndex.spells_in_index`); a
  borrower granted a version and then the version notched in keeps the new version's active copy, and melds it,
  when the old version's grant is removed by its Spell
- a lookup by spell_id answers that spell (0.2.8253; `test_spell_id_lookup_returns_that_spell_integration.py`,
  10 tests): in a dynamic world of a lender (English active and French parked on Greeter's index, the
  consumer Polite) linked to a borrower, `get_spell_by_spell_id` answers French's spell_id with French on both
  conduits and each spell_id with its own spell after a notch; `get_spell_permissions` answers each version's
  own permissions; an unknown spell_id raises ValueError and the old names raise AttributeError; a grant and
  an ungrant by French's spell_id proceed, the grant parking the copy on the borrower and the lender's
  outbound listing naming French; three guards keep the index-step answers - a transfer by the parked
  spell_id moves the whole index with English still active, a dependency grant after a notch contracts
  French, and a transfer with dependencies after a notch moves Greeter's index with French active
- a cleanup of an index's active version refuses while parked versions remain (0.2.8256;
  `test_direct_cleanup_refuses_active_member_with_parked_versions_integration.py`, 9 tests): in a dynamic
  world with English active and French parked on Greeter's index, contracted whole by a linked borrower,
  `English.cleanup()` and `cleanup_and_remove_spell` - by the Spell and by its spell_id - raise the
  multi-member RuntimeError naming the three remedies and change nothing (the index live and selecting
  English, both versions uncleaned and found by the frame, the lineage registered, the borrower's copies as
  staged, English meldable); `cleanup_spell(English)` raises its own refusal naming the same remedies; after
  a refusal each remedy works - a notch to French and then `cleanup_spell` of the parked English,
  `cleanup_spell(French)` and then `English.cleanup()`, `remove_from_spell_index(French)` and then
  `English.cleanup()` (French stays parked, alone in a fresh index); and English alone on its index is still
  removed by either door, its index cleaned and gone from the frame. Since 0.2.8318 `English.cleanup()` enters
  `cleanup_spell` and raises its refusal - the suite matches the part the texts share - and the Book's door is the
  private `_cleanup_and_remove_spell`, which keeps its own refusal
- a version moved into an index of its own is known to its frame (0.2.8259;
  `test_separated_version_is_known_to_its_frame_integration.py`, 12 tests): in a dynamic world with English
  active and French parked on English's index under English's binding (its own binding name until 0.2.8273),
  after `remove_from_spell_index(French)` the frame finds French's index under the lender and both Conduit
  lookups answer, parked and - once English is disposed, freeing the address the two share - notched active;
  a linked borrower's grant by spell_id gives a parked or an active copy as
  French is; a transfer by spell_id moves French to the target root; a second bind of French's spell_id is
  refused by another Book of the frame and of another frame, conjured or not; the lender's teardown takes
  French's index out of the frame and a new Book may bind French; moving French back leaves no registered
  index behind; and residency reads French parked in its own index, then active after a notch made
  once English is disposed
- a Book's teardown retires its parked versions (0.2.8260;
  `test_book_teardown_retires_parked_versions_integration.py`, 8 tests): after the root's teardown a version
  parked on a shared index, and one alone in an index `remove_from_spell_index` minted, read cleaned - the frame
  kept or collapsed - with the minted index cleaned and the version's own `cleanup()` returning; a direct
  `Spellbook.cleanup()` retires a version parked before conjure; the teardown unregisters the pools of an active
  and a parked managed version and cleans the parked Spell; an active-only Book and a parked version disposed
  first tear down as before
- a disposed version leaves every contract first (0.2.8261;
  `test_cleanup_releases_contracts_integration.py`, 10 tests): in a dynamic world with English active and
  French parked on a lender's index, contracted whole by a linked borrower, the lender's `cleanup_spell(French)`
  leaves the borrower no entry, borrowed id or member Detail of French, and the borrower's unlink afterwards
  leaves nothing; a notch to French staged again completes for the borrower, which melds it; a grant of parked
  French and a grant of Solo, the sole active member of its index, leave with their version (a meld of the
  disposed Solo raises KeyError); the Spellbook's own `cleanup_spell` and a lesser conduit's release the root's
  contracts, for a parked member and for a sole member whose index link goes too; the borrower drops the
  version while it is still live; and a refused cleanup of the active English changes no contract
- a notch to a version that fails its structural check stands, active and broken (0.2.8334, C15 of GitHub #209;
  `test_notch_refused_at_commit_integration.py`, 18 tests, rewritten to the new contract - 14 of them failing first:
  10 on 0.2.8333 and the 4 that pin the fresh check and `validate=False` on the tree before that parameter - and 4
  guards; the file keeps the name of the contract it pinned until then): in a dynamic world with English active on
  a lender's index, a staged version broken by a self-dependency (SelfMade) or by an ambiguous provider
  (TimedGreeter, two Clocks) is notched in and the call raises SpellbookValidationError once the notch has stood -
  its first line, asserted whole, says SelfMade is now the active version and broken and names English to notch
  back to, the report follows ("Spellbook validation failed. Broken spells: SelfMade.", [SELF_DEPENDENCY] or
  [AMBIGUOUS_PROVIDER]) and it is chained from the check's own SpellbookValidationError; the index selects the
  broken version, which holds the frame claim and the Book lookup, is active with its failed Phase-4 result while
  English is parked, and the lender's melds of it - by address and by spell_id - raise SpellbookValidationError
  while a meld of parked English raises KeyError; a second notch to the active broken version is a no-op that
  raises nothing; a staging at another address of the index is refused (ValueError, since 0.2.8273) and leaves that
  address unclaimed; an index-linked borrower follows the notch (its active and parked copies swap) and its meld of
  the broken version raises, and after the lender's notch back it follows again and its consumer (`Speaker`) greets
  "hello"; a notch back to English raises nothing and restores it for lender and borrower, and a sound notch after a
  broken one moves both; the Nexus record moves to the broken version; a minted index's activation - refused for the
  address while English holds it, then notched once English is disposed - stands, its first line saying the index
  had no active version before it, the version active, tracked, claimed, routed and published; the Book flag stays
  up after a broken notch and falls once a notch back and one meld of English have run; with MutationResearch
  active a broken notch journals its promotion, as a standing one does; every notch checks its version fresh - a
  second notch to SelfMade after a notch back raises again, TimedGreeter passes its next notch once the second Clock
  is disposed after its failed check, and raises on its next notch once a second Clock is bound after its passed
  check; and `validate=False` runs no check - the notch to SelfMade raises nothing, SelfMade is active with no
  Phase-4 result and the borrower follows it, and `validate_resolution()` and its meld raise
  SpellbookValidationError. From 0.2.8262 to 0.2.8333 the file pinned the refusal (14 tests): the error's first
  line said the notch did not happen and named English, the report and the cause following; the index, the active
  and parked maps, the frame claim and the Book lookup stayed on English, which melded by address and by spell_id; a
  retry was refused again; the borrower kept its copies and its consumer melded English; a notch back was a no-op
  and a sound notch after a refusal moved lender and borrower; the Nexus record stayed on English; a minted index
  refused for its structure stayed parked, untracked, unpublished and unclaimed; the Book flag fell after one meld of
  English; and a refused notch journaled nothing while a standing one journaled one promotion
- one active spell per address (0.2.8279-0.2.8280; `test_one_active_spell_per_address_integration.py`, 18
  tests, 110 cases, each run once per address shape of the shared support, in fresh singletons): a second spell
  at a held address is refused - RuntimeError naming the address and its holder, nothing registered - by a bind
  before or after conjure, a second Book of the frame, a scan (which keeps its first declaration), a borrower
  holding a contracted copy and a lesser upgraded to a root; `bind_inactive` and `add_to_spell_index` refuse an
  index of another binding (ValueError) and the move of an active version; a notch never makes a version split
  off or staged at a held address active; a transfer within the frame moves the holder itself, while a transfer
  or a link across frames is refused with nothing moved and the target frame's address left free; a copy shared
  to a borrower serving the address stays parked, and an index with no active version is not index-linked
- class lookups hidden by a frame (0.2.8281; `test_class_lookup_hidden_by_a_frame_is_refused_integration.py`,
  18 tests, 117 cases, whole report texts): six placements of English - a Protocol frame with and without a
  binding name, a category with and without one, bare under a binding name, two frames - asked for by a class,
  string, `Optional[English]` or `SpellMap(English)` consumer (and a named SpellMap where a framed English
  carries that name) refuse conjure in automatic and dynamic worlds, and a late bind, which since 0.2.8316 (#330)
  is undone, so nothing stays under its spell_id and a retry is refused again (until then the consumer stayed
  registered and every meld of it was refused, an override as without); 6a, 6b, finding d and the cleanup ruling
  reach their registered refused consumer through the ORDER path of 6c (`_refused_by_arrival`);
  `list[English]` refuses an automatic conjure and is injected [] with Phase 6's WARNING
  in a dynamic world; controls: English bound bare, alone or beside a framed version, a named SpellMap reaching
  English bare under that name, nothing bound (where, since 0.2.8303, the `SpellMap(English)` consumer conjures and
  waits as an unresolved input, #329); re-gate paths 6a, 6b and 6c with its ORDER control;
  UnresolvedInputError naming the address on a stale plan and in the root a transfer leaves ungated;
  `cleanup_spell` of the only hidden provider leaves the refusal, by the owner's ruling. Five cases are strict
  xfails on GitHub #210: the transfer that brings the class in framed, a dependent melded during a refusal, and
  three contract and link departures
- a SpellMap consumer bound before its provider waits for it (0.2.8303, #329;
  `test_spellmap_consumer_waits_for_its_provider_integration.py`, 4 tests, whole meld texts): after conjure a
  frame-addressed SpellMap consumer binds before its provider, its meld raises UnresolvedInputError naming the
  SpellMap, and it melds with the provider once that is bound; the reported configure batch with two consumers
  ahead of their providers; the class form `SpellMap(Class)` with its class bound bare later; conjure with the
  address empty, then a meld override
Key Files (C1):
- `tests/integration/melder/spellbook/test_spellbook_integration_core.py`
- `tests/integration/melder/spellbook/test_spellbook_integration_scan_bind.py`
- `tests/integration/melder/spellbook/test_spellbook_integration_resolution_contract.py`
- `tests/integration/melder/spellbook/test_spellbook_integration_public_api.py`
- `tests/integration/melder/spellbook/test_spellbook_integration_spell_crafter.py`
- `tests/integration/melder/spellbook/test_spell_compiler_system_integration.py`
- `tests/integration/melder/spellbook/test_spellbook_qualified_same_name_regressions.py`
- `tests/integration/melder/spellbook/test_spellbook_integration_validation_system.py`
- `tests/integration/melder/spellbook/test_managed_bind_options_integration.py` (2026-10-15)
- `tests/integration/melder/spellbook/test_spellbook_integration_parked_before_conjure.py` (2026-10-16)
- `tests/integration/melder/spellbook/test_direct_cleanup_refuses_active_member_with_parked_versions_integration.py` (2026-10-18)
- `tests/integration/melder/spellbook/test_separated_version_is_known_to_its_frame_integration.py` (2026-10-19)
- `tests/integration/melder/spellbook/test_book_teardown_retires_parked_versions_integration.py` (2026-10-19)
- `tests/integration/melder/aether/conduit/test_notch_spell_by_id_integration.py` (2026-10-16)
- `tests/integration/melder/aether/conduit/test_index_moves_by_spell_id_integration.py` (2026-10-16)
- `tests/integration/melder/aether/conduit/test_spell_index_meld_and_contract_lifecycle.py` (2026-10-16)
- `tests/integration/melder/aether/conduit/test_spell_id_lookup_returns_that_spell_integration.py` (2026-10-17)
- `tests/integration/melder/aether/conduit/test_cleanup_releases_contracts_integration.py` (2026-10-19)
- `tests/integration/melder/aether/conduit/test_notch_refused_at_commit_integration.py` (2026-10-19; rewritten
  2026-12-14, C15 of #209)
- `tests/integration/melder/aether/conduit/test_one_active_spell_per_address_integration.py` (2026-11-07)
- `tests/integration/melder/spellbook/test_class_lookup_hidden_by_a_frame_is_refused_integration.py` (2026-11-08)
- `tests/integration/melder/spellbook/test_spellmap_consumer_waits_for_its_provider_integration.py` (#329, 2026-11-16)

### Subcomponent: Conduit Integration Cluster
Parent Component: Integration Runtime Suite
Purpose:
- validate conduits through the real meld front door: lineage, clusters,
  SpellSpaces, links, contracts, lifecycle and teardown
Protects:
- existence semantics across lineages, clusters and SpellSpaces (including scope
  ordering and structural resolution alignment), and SpellSpace isolation across
  threads
- link and contract transactions (a standalone add admits its own transaction;
  clearing a contract keeps the link), ownership transfer end to end, and
  automatic-mode refusal of dynamic APIs
- teardown: idempotent cleanup that blocks meld, and dependents disposed before
  their dependencies; a failing disposal method no longer skips the object's later methods
  (0.2.80); conduit cleanup and a SpellSpace exit finish and then raise the failures as one
  ExceptionGroup (0.2.8203)
- door-held first builds (0.2.73): concurrent first melds of one root, on one
  conduit or in one shared SpellSpace, construct it and its dependency once
- a `many` belongs to the scope that built it (0.2.8267;
  `test_conduit_integration_many_child_belongs_to_the_scope_that_built_it.py`): a borrower that first melds a
  contracted `unique` and a cluster member that first melds a cluster holder dispose the `many` child they built
  when they tear down, once, while the holder lives on with its owner
- cluster lifetimes (0.2.8236-0.2.8237): a torn-down member or leader leaves its cluster (unelect and elect work,
  the cluster stays deletable, a failed transactional leave still drops it), an explicit leave unshares the leaver's
  roots from every member, the cluster's object survives a leader change and is disposed once by deletion or frame
  teardown, a failing disposal is raised after the deletion, and only the elected leader purges it
- holder cleanup (0.2.8267; `test_conduit_integration_holder_cleanup_leaves_its_many_children.py`): purging a holder -
  whole or one instance, with or without disposal methods, in a spellspace and by the owner of a `unique` - runs only
  the holder's own methods and leaves its `many` child to the store that built it, which disposes it once at its end
  and raises a failing child's disposal there; a `many` purge of the child's spell disposes every child its store
  recorded; an ownership move leaves the child in the store that built it (with `include_dependencies` it moves with
  its spell and is disposed once, at the target); teardown disposes a holder before its `many` child
- transfer default (0.2.8239): a default transfer keeps a `unique` as one object and moves a tracked `many` object;
  `move_creations=False` builds a new instance on the target
- managed pools (0.2.8243-0.2.8246; `test_conduit_integration_managed_quantity_pool.py`): conjure, a dynamic
  conjure and post-conjure binds composing each version's pool in the root's store; root teardown disposing
  what the pool holds and an out object's recorded child, never the object; purge 0 and `cleanup_spell`
  leaving the pool; the live probes reading the root's pool, from a lesser too
- leases through real worlds (`test_conduit_integration_managed_spell_quantity.py`): roots in two frames and
  two binding names in one root leasing from their own pools, a dynamic late bind, a notch leasing from the new
  version's pool while the old one keeps its objects, a borrower and a lesser leasing from the owner root's
  pool, and a restored world leasing from an empty pool
- the release registry (`test_conduit_integration_release_managed_spell.py`): conjure registers and teardown
  unregisters; a notch moves a same-class release; two binding names need `spell_id`, two roots are told apart
  by `conduit` (a lesser names its root) and a cleaned conduit filter is refused; Aether's teardown leaves the
  next boot an empty registry
- ownership transfers (`test_conduit_integration_managed_transfer.py`): a move carries the pool, its idle
  objects and the stamp, releases reach the moved pool and a parked version notched in leases from its moved
  pool; no move gives the target fresh pools and disposes nothing; a failed transfer, with or without a move,
  leaves the pools, the stamps and a `unique` object with the owner; a parked `unique` version moved and
  notched in stores its object in the target
- a managed spell's settings outside its spell_id (0.2.8254; `test_conduit_integration_managed_settings_rebind.py`, 3
  tests): staging the class again on its SpellIndex with only another limit is refused as the same spell and
  changes nothing; `cleanup_spell` then `bind` with limit 2 keeps the spell_id and the pool, leases up to 2,
  refuses a third and takes back the object leased before; elastic with three idle objects rebound
  limited_quantity 1 keeps all three alive and counted and disposes one at the next release above the limit. The
  other managed files make their second versions differ in identity - another class, or other disposal methods -
  where they differed in settings
- contract consumers and dependents following a provider change (0.2.8250;
  `test_conduit_integration_notch_revalidation.py`, 16 tests): a borrower's contract consumer follows its
  lender's notch, notch back and repeat notch with one 5-11 pass each and none on warm melds, an object built
  before keeping its provider; a notch marks the consumer and builds nothing; a `unique` consumer keeps its
  object and builds the new version after a purge; a notch to an unresolvable version raises the first meld's
  UnresolvedInputError and the notch back recovers; an index destroy, an index uncontract and a version
  uncontract fail the consumer with SpellbookValidationError naming the contract and its remedy; a notch back
  makes a parked version grant active again (one pass; a linked peer that never borrowed it gains nothing), and
  a grant of a parked version becomes active when the lender notches to it; dependents one and two hops from a
  notched dependency build its new version whichever end melds first (C1-C3); C4, a class annotation of an index
  filed under the category "Dep", is refused with HIDDEN_PROVIDER since 0.2.8281 - at conjure, and at a late bind
  while Dep is active, which since 0.2.8316 (#330) is undone; bound while Dep2 is active, PClass melds as an
  UnresolvedInputError (an override supplies Dep), is refused at its meld after the notch back, released by the
  next notch to Dep2 (6b) and refused again after the notch back, while `SpellMap(spellframe="Dep")`
  follows the index d1, d2, d1, d2, d1 (corrected 2026-11-08; this entry read "or raise the first meld's error when the
  annotation does not select it", and 0.2.8278 had made it an unresolved input before, after and back); a
  contract consumer's dependent compiled before the link resolves the linked provider;
  a dependency notch in the lending Book reaches the borrower's dependents; and four threads melding
  against 20 notches, passing since 0.2.8275 (its non-strict xfail deleted when TASK-2026-10-16-order_inflight_borrower_melds_against_notch_fanout
  closed: 40 of 40 GIL-off runs); and design 2's three cases - a borrower meld issued during the lender's fan-out waits
  for the notch and builds the new version, a fan-out error undoes the whole notch, a borrower bind during the fan-out
  finishes after it
- probes and purges during notches (0.2.8269; `test_conduit_integration_probe_and_purge_during_notches.py`, 1 test,
  2 cases): while one thread notches two indexes back and forth - at least 40 turns, and until each of two prober
  threads has run 20 rounds - the probers, from the lender and from a borrower whose index links follow the
  notches, probe both versions of a `unique` index (each live, each answered as itself) and purge both versions of
  a `many` index (0 each); nothing raises, no answer names another version and no object is disposed
- the creation-cache save against a rename Windows itself refuses (2026-10-24, tests only;
  `test_conduit_integration_windows_held_cache_bundle.py`, 4 tests, marked `integration` and skipped off
  Windows): nothing is injected - `_HeldFile` holds the bundle open with `open(..., "rb")`, which on Windows
  shares read and write access but not delete access, and `_RenameSpy` records each rename onto the bundle and
  refuses none itself. The premise: a rename onto a held file raises PermissionError and is allowed once the
  handle closes. A hold the spy ends after two refusals lets the save retry and return True, the bundle alone
  in its folder with both payloads; a hold that outlasts the retries makes the save return False after exactly
  `REPLACE_ATTEMPTS` refusals, the bundle byte for byte as before, no temp file left and one WARNING, and the
  next save writes everything the refused one kept; a late spell's first meld while its root's bundle is held
  returns its object, a second meld the same object with no further rename, and after the hold a later spell's
  first meld saves the bundle with both plans. Each test prints what it saw (run with `-s`)
Key Files (C1):
- `tests/integration/melder/conduit/test_conduit_integration_concurrency.py`
- `tests/integration/melder/conduit/test_conduit_integration_lifecycle.py`
- `tests/integration/melder/conduit/test_conduit_integration_links_contracts.py`
- `tests/integration/melder/conduit/test_conduit_integration_existence.py`
- `tests/integration/melder/conduit/test_conduit_integration_scope_resolution_alignment.py`
- `tests/integration/melder/conduit/test_conduit_integration_spellspace_scope_safety.py`
- `tests/integration/melder/conduit/test_conduit_integration_disposal_ordering.py`
- `tests/integration/melder/conduit/test_conduit_integration_disposal_failures.py`
- `tests/integration/melder/conduit/test_conduit_integration_transfer_ownership.py`
- `tests/integration/melder/conduit/test_ordered_disposal_runtime.py`
- `tests/integration/melder/conduit/test_conduit_integration_door_held_first_build.py`
- `tests/integration/melder/conduit/test_conduit_integration_many_child_belongs_to_the_scope_that_built_it.py` (2026-10-24)
- `tests/integration/melder/conduit/test_conduit_integration_cluster_member_lifetime.py` (2026-10-14)
- `tests/integration/melder/conduit/test_conduit_integration_holder_cleanup_leaves_its_many_children.py` (2026-10-24)
- `tests/integration/melder/conduit/test_conduit_integration_managed_quantity_pool.py` (2026-10-15)
- `tests/integration/melder/conduit/test_conduit_integration_managed_spell_quantity.py` (2026-10-15)
- `tests/integration/melder/conduit/test_conduit_integration_release_managed_spell.py` (2026-10-15)
- `tests/integration/melder/conduit/test_conduit_integration_managed_transfer.py` (2026-10-15)
- `tests/integration/melder/conduit/test_conduit_integration_notch_revalidation.py` (2026-10-16)
- `tests/integration/melder/conduit/test_conduit_integration_managed_settings_rebind.py` (2026-10-18)
- `tests/integration/melder/conduit/test_conduit_integration_probe_and_purge_during_notches.py` (2026-10-25)
- `tests/integration/melder/conduit/test_conduit_integration_windows_held_cache_bundle.py` (Windows only, 2026-10-24)

### Subcomponent: Multithreading Integration Cluster
Parent Component: Integration Runtime Suite
Purpose:
- run real threads against real runtime stacks and shared documents
Protects:
- link, bind and contract churn under concurrent meld workers, with orchestrated
  mutation lanes and mid-run cleanup
- the meld lock order: shapes that deadlocked while doors held the store lock now
  complete, each in its own child interpreter with a timeout backstop
- thread-safe first loads, private cursors and consistent search, walk and impact
  results on the packaged system documents and the agent text reader
- deterministic index publication (2026-09-28): an Event pauses the first mapping constructor while
  another public lookup runs; all four views must return complete data. A failing mapping constructor
  must propagate its error and permit a successful retry. Existing simultaneous-load tests remain.
- a contract mutation inside a meld's resolution pass (0.2.8227): a link sever or an uncontract is forced to
  finish just before the Phase 9 contract or runtime processor (the two that raised RuntimeError on a pool
  miss); the meld must raise SpellbookValidationError, never PhaseExecutionError, and the consumer melds again
  once the contract returns
- the explicit mark (0.2.8250): with the per-meld contract scan retired, a warm meld of a satisfied consumer no
  longer compiles, so each mid-resolution test marks the consumer as a provider change does
  (`mark_contract_dependents_dirty`) before its forced meld
Key Files (C1):
- `tests/integration/melder/multithreading/test_multithreading_link_bind_contract_features.py`
- `tests/integration/melder/multithreading/test_contract_mutation_during_meld_resolution_integration.py`
- `tests/integration/melder/multithreading/test_multithreading_spell_system_states.py`
- `tests/integration/melder/multithreading/test_multithreading_meld_lock_order_deadlock.py`
- `tests/integration/melder/multithreading/test_multithreading_system_document_view.py`
- `tests/integration/melder/multithreading/test_multithreading_agent_text_reader.py`

### Subcomponent: Live Sim Integration Cluster
Parent Component: Integration Runtime Suite
Purpose:
- bootstrap a small application the way a user would, in automatic and dynamic
  mode, and meld its root
Protects:
- automatic bootstrap resolving the application with interface-typed
  dependencies; dynamic bootstrap contracting owner dependencies into linked
  conduits before the application resolves
Key Files (C1):
- `tests/integration/melder/live_sim/bootstrap.py`
- `tests/integration/melder/live_sim/conftest.py`
- `tests/integration/melder/live_sim/test_live_sim_automatic.py`
- `tests/integration/melder/live_sim/test_live_sim_dynamic.py`

### Subcomponent: Mock Spellbook Fixtures
Parent Component: Mock Fixture Corpus
Purpose:
- provide fake classes/modules for scan/bind and spellbook behavior
Key Files (C1):
- `tests/mocks/spellbook/core_classes.py`
- `tests/mocks/spellbook/contract_classes.py`
- `tests/mocks/spellbook/scan_bind_module_core.py`

### Subcomponent: Mock Crystallizer Harnesses
Parent Component: Mock Fixture Corpus
Purpose:
- provide deterministic spell-crystal and synthetic-module harness data for
  crystallizer unit/component/integration graph cases
- the harness spell double carries `aetheric_frame = "default"`, which SpellCrystal reads for its custody key
  (0.2.8214), and a `binding_hash` - the SHA256 of "binding:" and its spell_id, a fixed 64-hex value per
  spell_id - which SpellCrystal records (record 4.3.0, 0.2.8258)
Key Files (C1):
- `tests/mocks/crystallizer/spell_crystal_harness.py`
- `tests/mocks/crystallizer/synthetic_module_harness.py`

## Method-Level Call Flows (C1)

### Flow: Pytest Bootstrap
1. pytest starts from `pyproject.toml`.
2. collection is rooted at `tests/`.
3. `tests/conftest.py` prepends `src/` to `sys.path`.
4. tests import local `melder` modules from the workspace.

### Flow: Singleton Reset And Re-Boot
1. an autouse fixture calls `AetherUtilitySystem._reset_singleton_for_tests()`,
   `Nexus._reset_singleton_for_tests()` and `Aether._reset_singleton_for_tests()`.
   A reset cleans and forgets the instance; it boots nothing.
2. the fixture boots `Aether()`, which builds the Nexus and the other hosted
   roots, and binds it to the class-level references its tests use. Three exist in
   src: `Spellbook._aether` (a `ClassVar`), `CommandSystem._aether` and
   `StaticFrameViewer._aether`. `Conduit` has no class-level `_aether`, so the
   `Conduit._aether = ...` lines many test files carry set an attribute nothing
   reads.
3. test builds runtime fixtures.
4. teardown repeats steps 1-2; `tests/unit/melder/aether/conduit/conftest.py:65-85`
   is the model. A teardown that stops after step 1 leaves no world, and the next
   file's `Spellbook()` raises "Nexus must be initialized with an Aether instance".
   `tests/unit/melder/test_system_document_view.py:51-84` did that until
   2026-09-26 (its teardown now ends by booting); the registration-guard file now
   boots its own world (`tests/unit/melder/test_melder_registration_guard.py:22-45`).

### Flow: Viewer Matrix Fixture Build
1. helper builds one `FrameDescriptor`.
2. helper builds one compiled ACL surface.
3. helper creates one `FrameViewer` around those fixtures, over a `ViewerProjectionRiftDouble` that owns one open
   `RiftGate`: every viewer read takes the calling thread's ticket on it (0.2.8301, GitHub #274, step 3).
4. unit/component/integration tests drive viewer methods over the same shared
   support shape.

### Flow: Static Rift JSON Bench
1. harness builds `Aether`, `Spellbook`, root + lesser `Conduit`, `Nexus`,
   `Rift`, `StaticRiftSpace`, viewer, command system, and workstation.
2. harness exposes a JSON-like dispatcher.
3. request matrix and turn-script tests drive the live room.
4. harness cleanup tears down owned runtime objects.

### Flow: Capability Rift JSON Bench
1. harness builds two Spellbooks/conduits plus one capability Rift stack.
2. harness exposes the same JSON-like surface concept over capability-room
   behavior.
3. request matrix and turn-script tests drive the live capability room.
4. harness cleanup tears down owned runtime objects.

### Flow: CI Runtime Qualification
1. the workflow sets `PYTHON_GIL: "0"` and runs `run_runtime_tests.py` with
   `--report` and `--coverage-report` (`.github/workflows/test-runtime.yml:76-79`).
2. `main` parses its arguments, imports pytest and calls
   `require_free_threading(sys.version_info, Py_GIL_DISABLED, sys._is_gil_enabled())`,
   which raises `RuntimeError` unless the process is 3.14+, free-threaded and
   running with the GIL off.
3. `pytest.main(["-q", "tests/unit", "tests/component", "tests/integration",
   "--junitxml=..."])`, plus `--cov=melder --cov-branch --cov-report=xml:...` when
   a coverage report was requested.
4. `require_free_threading` runs again on the same process, then `main` returns
   pytest's exit code unchanged.
   EVIDENCE: .github/scripts/run_runtime_tests.py:10-50

### Flow: Candidate Provenance Check End To End
1. `CandidateRun(provenance, monkeypatch, tmp_path)` replaces every boundary of
   `verify_candidate`: `package_version` (0.2.8300), `verified_files` (`build_files()`: a wheel
   and an sdist), `fetch_provenance` (answers from `documents`), `tool_environment` (a path;
   nothing is built), `subprocess.run` (plays the verifier: reads the request, keeps the bytes
   each entry names, answers from `outcomes`, which refuse the two tampered controls) and
   `git_output`; the fetch, the tool and the verifier stand-ins record what crossed them.
2. `serve(wheel_claims, sdist_claims)` makes TestPyPI hold one attestation per built file:
   `Signer.provenance` around a certificate `Signer.certificate` writes element by element
   (`Der`) with the claims a release-candidate run in `pypitest` signs with.
3. `verify_candidate(dist, report, rerun_environment())` runs as a failed-jobs re-run (attempt 2
   of a run whose attempt 1 uploaded only the wheel): the run's variables and the upload record
   are read, the recorded control is checked, then each file's provenance (publisher record,
   statement, certificate claims), then one verifier process on all five entries (three
   controls, two candidates), then the report is written.
4. `test_every_candidate_file_is_checked_in_all_five_layers` asserts the entries' order, the
   wheel's exact run invocation (attempt 1) beside the sdist's patterns, that every stored
   provenance is the bytes TestPyPI answered, one tool environment and the report field by
   field. The refusal tests assert what never happened: no tool, no verifier request and no
   report when a standard-library layer refuses first
   (`test_a_wrong_signer_is_refused_before_the_tool_is_built`), and no fetch when the lock no
   longer installs the control (`test_the_controls_are_checked_before_testpypi_is_asked`).
   EVIDENCE: tests/unit/github_workflows/test_candidate_provenance.py:937-1097
   EVIDENCE: .github/scripts/testpypi_provenance.py:757-793

### Flow: Release Provenance Check End To End
1. `ReleaseRun(release_provenance, monkeypatch, tmp_path)` replaces every boundary of `verify_release`:
   `package_version` (0.2.8300), `released_files` (records the directory, version and tag it is asked for and
   answers a wheel and an sdist), `fetch_provenance` (answers from `documents` and records the policy it was
   given), `tool_environment` (a path; nothing is built), `subprocess.run` (plays the verifier: reads the request,
   keeps the bytes each entry names, answers from `outcomes`, which refuse the two tampered controls) and
   `git_output`; the fetch, the tool and the verifier stand-ins record what crossed them.
2. `serve(wheel_claims, sdist_claims, publisher=None)` makes PyPI hold one attestation per released file:
   `ReleaseSigner.provenance` puts a certificate `ReleaseSigner.certificate` writes element by element (`Der`),
   with the claims a run of `python-publish.yml` in `pypi` signs with, into the candidate tests' provenance
   document under PyPI's publisher record.
3. `verify_release(dist, report, ReleaseSigner.environment())` runs as a re-run of the check alone (attempt 2 of a
   run whose attempt 1 uploaded): the run's variables, the upload's attempt, the version and the tag-checked files
   are read, the recorded control is checked, then each file's provenance (publisher record, statement,
   certificate claims), then one verifier process on all five entries (three controls, two `release:` entries),
   then the report is written.
4. `test_every_released_file_is_checked_in_all_five_layers` asserts the tag handed to the distributions check, one
   fetch per file with the release policy, the entries' order, each file's exact identity (every claim, no
   pattern), that every stored provenance is the bytes PyPI answered, one tool environment and the report field by
   field; `test_a_dispatched_release_is_checked_against_prod` runs the same check from a dispatch on prod with no
   tag. The refusal tests assert what never happened: no tool, verifier request or report when a standard-library
   layer refuses first (`test_a_wrong_signer_or_publisher_is_refused_before_the_tool_is_built`), no file read and
   no fetch when the run is not the release's (`test_the_run_is_checked_before_anything_is_read`), and no fetch
   when the lock no longer installs the control (`test_the_controls_are_checked_before_pypi_is_asked`).
   EVIDENCE: tests/unit/github_workflows/test_release_provenance.py:458-652
   EVIDENCE: .github/scripts/pypi_provenance.py:208-251

### Flow: Concurrent-Writer Stand-In
1. the regression builds a real Spellbook, binds `PoolConfig`, `PoolRepository` and
   `PoolService`, and conjures, so every compiler pass has a real graph.
2. it replaces `spellbook._spell_id_pool` with `_GrowsWhileIterated`, a dict whose
   `items`/`values`/`keys`/iteration insert one entry after yielding the first,
   which is what a live iteration sees when another thread binds; its `copy()`
   returns the entries as they were, as a real pool's copy does.
3. each test runs one pass - a structural rerun, Phase 5 local, Phases 5 and 6
   frame-wide, the Phase-8 walk - and asserts the pass completes (and, for Phase 5,
   that an entry with no registered state is left out). On source that iterates the
   live pool they fail as the race did: "dictionary changed size during iteration",
   "requires a live SpellSystemState", or a Phase-8 walk that returns None.
   EVIDENCE:
   - tests/unit/melder/spellbook/spell_compiler/phases/test_compiler_pool_snapshot_reads.py:51-103
   - tests/unit/melder/spellbook/spell_compiler/phases/test_compiler_pool_snapshot_reads.py:148-235

### Flow: FrameLink Cleanup Guard Stand-In
1. `test_frame_link_cleanup_rechecks_cleaned_inside_lock` installs `_CoordinatedLock`, whose first
   entry clears a one-shot trigger before calling the real `FrameLink.cleanup` again. Nested entry
   acquires the RLock without firing the trigger, and that cleanup retires the actual fields and the lock:
   FrameLink's cleanup deletes `_lock` last, by the owner's decision of 2026-11-08, while FrameLinkContract keeps
   its lock as the documented exception (this note read "since 0.2.8288 cleanup keeps `_lock` as a tombstone").
2. The outer entry then acquires the retained lock object. The inside-lock cleaned-state guard
   returns before any retired field is touched, and the context manager releases the acquisition.
3. The test checks the cleaned latch, metadata's cleaned-state refusal and repeated cleanup. A
   missing inside-lock guard raises in the test thread; no coordination worker can time out or hang.
   EVIDENCE: tests/unit/melder/aether/test_frame_link_runtime_contracts.py:149-195 (it read 145-191, then 254-300)

### Flow: FrameLink Lifecycle Race Stand-Ins
1. D1, the contract only: `_contract_with_lock_read_hook` builds an instance of a per-test `__slots__` subclass
   whose `_lock` is a `_LockReadHook` over `FrameLinkContract.__dict__["_lock"]`; the test arms it with
   `cleanup`. Until the owner's decision of 2026-11-08 the link file did the same with its own copy (this step
   read "D1, both files"); FrameLink's cleanup deletes `_lock` again, and the link's D1 test was removed.
2. the test calls `cleanup()`: it passes the outer `_cleaned` check, and its `with self._lock` reads the slot
   through the hook, which disarms and first runs the armed cleanup to completion - that cleanup's own `_lock`
   read is plain. The outer call then loads `_lock`, kept as the contract's tombstone, takes it, meets
   `_cleaned` under it and returns; a later read raises the RuntimeError. While cleanup deleted `_lock`, that
   load raised AttributeError.
3. D2 before the lock load, the contract only: the same hook is armed and one of the four lock-guarded reads
   runs; the cleanup runs inside its `_lock` load, and its check under the lock raises the RuntimeError.
4. D2 while waiting on the lock, the contract only: `_CleanupBeforeAcquireLock` installed as `_lock` runs a
   complete cleanup at its first entry - the cleanup's own entry acquires plainly - and then acquires its real
   `RLock`, so the read holds the lock over a cleaned contract whose state is deleted; its check under the lock
   raises the RuntimeError where the read raised AttributeError on that state.
5. no thread runs and nothing waits: the order comes from the nesting, never from timing. The concurrent
   cleanups of both files use `CleanupRecheckHandshake` instead (see `### Flow: Cleanup Recheck Handshake`).
   EVIDENCE:
   - tests/unit/melder/aether/test_frame_link_contract_profiles.py:14-179
   - tests/unit/melder/aether/test_frame_link_contract_profiles.py:406-470
   - tests/unit/melder/aether/test_frame_link_runtime_contracts.py:73-96 (the link's teardown, `_lock` with it;
     the link's `_LockReadHook` at 12-115 and D1 test at 364-384 were removed 2026-11-08)
   - src/melder/nexus/rift/frame_link/frame_link_contract.py:124-162
   - src/melder/nexus/rift/frame_link/frame_link_contract.py:188-276
   - src/melder/nexus/rift/frame_link/frame_link.py:132-168 (it read 129-165)

### Flow: Rift Attach And Refresh Race Stand-Ins
1. the autouse `_isolated_runtime` fixture resets the utility system, Nexus and Aether and binds a fresh Aether to
   `Spellbook`, `Conduit` and `CommandSystem` before and after each test; `_build_world` builds a dynamic
   `default` frame with descriptor truth (one `_Pricing` spell bound under spellframe `pricing`, its root
   conjured), activates Nexus with multiple target frames on (a cap of 8, `default` the one allowed name), and
   creates one capability Rift, attaching `default` first when the test needs a linked Rift.
2. R4, two attaches: a class-level monkeypatch of `Nexus._reserve_target_frame` reserves and then, once, runs a
   complete second `create_frame_link` of the same frame, so the inner attach publishes first and the outer one
   meets the published contract under the Rift lock and gives its reservation back. The removal case patches the
   same step to run `Nexus.remove_rift` after the reservation, so the outer attach finds the Rift cleaned there.
3. R5 before the apply: a patch of `Nexus.create_frame_projection_sets_for_rift` keeps the sets it built and runs
   `remove_rift` before returning them, so `_apply_projection_sets` is handed sets for a cleaned Rift.
4. R5 while waiting on the lock: `_RunBeforeFirstAcquireLock` installed as the Rift's `_lock` runs `remove_rift` at
   its first entry - the removal's own entries acquire its real `RLock` plainly - and then acquires, so the apply
   holds the lock over a cleaned Rift whose registry is deleted. It is the Rift-side twin of the FrameLinkContract
   tests' `_CleanupBeforeAcquireLock` (`### Flow: FrameLink Lifecycle Race Stand-Ins`).
5. no thread runs and nothing waits: the order comes from the nesting, never from timing. The tests assert the
   corrected outcome - one contract and a count of 1 that the removal takes to 0, no count left by the removed
   attach, every built set cleaned - and the cleaned RuntimeError where one is due. Since the Rift gate (0.2.8301)
   the nested removal runs on the attaching thread, inside the `create_frame_link` door, so its drain does not wait
   for that thread's own ticket and the schedules are unchanged (the module itself did not change).
   EVIDENCE:
   - tests/component/melder/aether/test_rift_component_concurrent_attach_and_refresh.py:42-98
   - tests/component/melder/aether/test_rift_component_concurrent_attach_and_refresh.py:101-164
   - tests/component/melder/aether/test_rift_component_concurrent_attach_and_refresh.py:167-271
   - src/melder/nexus/rift/rift.py:617-776 (remapped 2026-11-09 at 0.2.8301, the door and its untagged body
     `_create_frame_link`; it read 559-678, and 456-572 before 0.2.8292)
   - src/melder/nexus/rift/rift.py:884-952 (it read 786-854, and 680-748 before 0.2.8292)
   - src/melder/nexus/nexus.py:3744-3802 (it read 3499-3557, and 3477-3535 before 0.2.8292)

### Flow: Rift Agents And Teardown Handshakes
1. the autouse `_isolated_runtime` fixture resets the utility system, Nexus and Aether and binds a fresh Aether to
   `Spellbook`, `Conduit` and `CommandSystem` before and after each test; `_build_world` conjures a dynamic,
   Rift-enabled `default` frame (AI-native for a codegen room) with one `_Pricing` spell, and `ledger` with
   `_Ledger` when asked, activates Nexus (multiple target frames, a cap of 8), creates `pricing_rift` of the given
   room type and attaches `default`.
2. each other agent is an `_Agent`: a daemon thread built at construction - so a lock stand-in can watch it before
   it starts - that keeps what its call returned or raised; `run_and_join_within_bound` is how agent code waits on
   another agent. `_AgentTool` is what the agents keep on the workstation: calling it, its `run` and its `cleanup`
   each run one step of agent code on the caller's thread.
3. W5: the step starts and joins another agent's call - `get_target_attribute` from a `call_target` target,
   `list_conduit_names` from an `execute_target_method` method or from a class-level patch of
   `CodegenSystem.execute_codegen_request` that then delegates - and the test asserts the join finished within the
   bound; the `cleanup_target` test selects the next target from inside the spent tool's cleanup, on one thread.
4. W4, W6, C3: `_HandshakeLock`, installed as a Melder object's `_lock`, wraps a real `RLock` and sets `reached` at
   one watched thread's first entry, before it acquires (waiting for `proceed` when given): the removal's first
   entry into the workstation lock (W4, W6) or the command lock (C3) is the point the other agent waits for. W4
   holds the agent inside its command with a room pre-hook; W6 holds the binder's room event at the room lock's
   first entry until the removal progressed; C3 holds the link's refresh in a patched
   `Nexus.create_frame_projection_sets_for_rift` after the sets are built. `_Agent.still_running` joins both within
   one shared bound and names any thread still alive. Since the Rift gate (0.2.8301) the point each agent waits for
   is the removal closing the gate: `_announce_the_removal_closing_the_gate` patches `RiftGate.close_terminally` to
   set an event on the remover's thread, and `_count_the_threads_inside_at_teardown` patches
   `Rift._clean_owned_state` to record the gate's ticket count there; the agent's call must now return normally
   and the count must be 0 - the removal waited for the agent.
5. R4's residual, on the test thread: a patched `Nexus._reserve_target_frame` reserves `ledger`, starts the removal
   and waits until a patched `Rift._clean_owned_state` holds it on the removal's thread - past its registry phase -
   so the attach publishes onto the marked Rift; the teardown proceeds once the attach finished. Since 0.2.8301 the
   attach runs through the untagged `Rift._create_frame_link`, which holds no ticket; the new public-door test runs
   the same schedule through `create_frame_link` and waits only until the removal closed the gate, then asserts
   that the attach refreshed before any teardown began and that the removal gave `ledger`'s count back with
   `default`'s.
6. order comes from nesting or from events set at those points, never from sleeps; `_Handshake.BOUND_SECONDS`
   (5 s) only turns a deadlock, or a point never reached, into a failure, and `reraise_schedule_failure` reports a
   broken schedule as one.
   EVIDENCE (remapped 2026-11-09 at 0.2.8301; the test ranges read 78-206, 209-393, 396-498, 501-660, 663-852 and
   855-939, and the src ranges workstation.py 529-659, rift_space.py 268-333, rift.py 278-424 and nexus.py
   1266-1334; the last three test ranges remapped again 2026-11-22, GitHub #339, from 570-729, 732-968 and
   971-1157):
   - tests/component/melder/aether/test_rift_component_agents_and_teardown_do_not_deadlock.py:83-211 (`_Handshake`,
     `_Agent`)
   - tests/component/melder/aether/test_rift_component_agents_and_teardown_do_not_deadlock.py:214-462
     (`_AgentTool`, `_HandshakeLock`, the gate-close and teardown-count patches)
   - tests/component/melder/aether/test_rift_component_agents_and_teardown_do_not_deadlock.py:465-567 (the
     fixture and `_build_world`)
   - tests/component/melder/aether/test_rift_component_agents_and_teardown_do_not_deadlock.py:570-732 (W5)
   - tests/component/melder/aether/test_rift_component_agents_and_teardown_do_not_deadlock.py:735-971 (W4, W6, C3)
   - tests/component/melder/aether/test_rift_component_agents_and_teardown_do_not_deadlock.py:974-1160 (R4's
     residual, the public-door ordering)
   - src/melder/nexus/rift/rift_space/workstation.py:619-761
   - src/melder/nexus/rift/rift_space/rift_space.py:277-342
   - src/melder/nexus/rift/rift.py:297-443
   - src/melder/nexus/nexus.py:1358-1530

### Flow: Rift Gate Drain Handshakes
1. the autouse `_isolated_runtime` fixture resets the singletons around each test; `_build_world` conjures the
   dynamic, Rift-enabled `default` frame with one `_Pricing` spell, activates Nexus with
   `projection_refresh_gate_timeout_seconds` set to the test's drain timeout (`_Handshake.*_TIMEOUT_SECONDS`), and
   creates one capability Rift attached to `default`.
2. an agent is an `_Agent` - a daemon thread built at construction that keeps what its call returned or raised -
   and stays inside its Rift call at a `_Hold`: `stay_inside` sets `inside` and waits for `release`, which every test
   sets in a `finally`. The holds sit in agent code (`_AgentTool`, run by `call_target` or
   `execute_target_method("run")`) or in a patched `Rift._get_required_view_projection`, which pauses the reader's
   first projection read while it holds the projection.
3. waiting is proven by one bounded window: `_remove_while_an_agent_is_inside` starts the agent, waits until it is
   inside, starts the removal and gives it `_Handshake.OBSERVATION_SECONDS` (0.5 s) to return - it must not - then
   releases the agent and joins both within `_Handshake.BOUND_SECONDS` (5 s). A drain that must time out counts as
   having waited once it took `MIN_WAIT_FRACTION` (0.8) of the installed timeout.
4. refusal: `_Newcomer.resolve_calls` binds each of the five `DOORS` to the Rift before anything removes it, and
   `knock` runs one on its own daemon thread, joined within `_Handshake.PROMPT_SECONDS` (1 s), expecting
   RuntimeError - while the removal waits for a held agent, or while a patched `Rift._clean_owned_state` holds the
   removal at its teardown.
5. re-entry and V1: a patched `RiftGate.close` announces an ACL refresh disabling the gate - the frame ACL change is
   real, a copy of the current rules registered under a new contract name (`_copy_of_the_current_acl`) - and the
   agent inside its command then makes its nested call (`_nested_call`: a command or a viewer read), which must
   return within the prompt bound; a patched `Rift.refresh_runtime_projections` records when the swap runs, which
   must be after the paused read finished.
6. `Nexus.cleanup` with three held agents installs `CLEANUP_TIMEOUT_SECONDS` (0.4 s) and asserts one shared
   deadline - about one timeout, not three - and a WARNING on the Nexus logger (`caplog`); the message wording is
   not pinned.
   EVIDENCE:
   - tests/component/melder/aether/test_rift_component_gate_drains_before_teardown.py:1-22 (the module contract)
   - tests/component/melder/aether/test_rift_component_gate_drains_before_teardown.py:64-408 (`_Handshake`,
     `_Agent`, `_AgentTool`, `_Hold`, `_Newcomer`)
   - tests/component/melder/aether/test_rift_component_gate_drains_before_teardown.py:411-621 (the fixture,
     `_build_world`, `_copy_of_the_current_acl`, `_nested_call`, the read pause, `_remove_while_an_agent_is_inside`)
   - tests/component/melder/aether/test_rift_component_gate_drains_before_teardown.py:624-1348 (the 13 tests)
   - src/melder/nexus/nexus.py:306-473, :1358-1530
   - src/melder/nexus/rift/rift_gate/rift_gate.py:316-628

### Flow: Cleanup Recheck Handshake
1. a two-caller `*_cleanup_rechecks_cleaned_inside_lock` test builds its object, creates
   `CleanupRecheckHandshake` (with `on_holder_ready` when the object must read cleaned while the holder waits),
   installs `handshake.lock` as the object's `_lock` and calls `handshake.run(obj.cleanup)`.
2. `run` starts the holder thread. Its cleanup passes the outer `_cleaned` check and enters the lock first: it
   takes the real `RLock`, sets `holder_entered` and waits for `contender_waiting`. `_await_holder` polls for
   `holder_entered` and fails early when the holder ends without entering.
3. `run` starts the contender. Its cleanup passes the outer check too - the holder has not finished - and
   enters as the contender: it sets `contender_waiting`, then blocks on the real lock.
4. the holder resumes, runs `on_holder_ready` when given and returns from `__enter__`; its cleanup tears the
   object down (or, when `on_holder_ready` marked it cleaned, returns at the inner recheck) and releases.
5. the contender acquires; its cleanup's inner `_cleaned` recheck returns before touching what the holder
   retired. Without the recheck the teardown runs again over state already gone, and `_call` keeps the
   resulting error for the test thread instead of losing it to the thread hook.
6. `run` joins both within `JOIN_SECONDS`, fails on a caller still alive and raises one AssertionError naming
   every caller's error; the test then asserts the object's state itself.
   EVIDENCE:
   - tests/_cleanup_recheck_support.py:77-117
   - tests/_cleanup_recheck_support.py:179-259
   - tests/unit/melder/aether/test_frame_link_contract_profiles.py:275-302 (it read 102-129 before GitHub #271)
   - tests/unit/melder/aether/test_frame_link_contract_profiles.py:380-403
   - tests/unit/melder/aether/test_frame_link_runtime_contracts.py:227-256 (it read 332-361)
   - tests/unit/melder/aether/dev_ops/change_control_manager/test_conflict_manager.py:34-60
   - src/melder/nexus/rift/frame_link/frame_link_contract.py:124-162 (it read 111-138 before GitHub #271)

### Flow: Managed Pool Stress Under Eight Threads
1. each test builds one `ManagedSpellQuantity` over a Spell stub (the mode, the limit, the timeout, a `reset`
   and a `close`) and hands a body to `_run_threads`, which starts eight threads behind one `threading.Barrier`
   and joins each with a timeout: a thread still alive fails the test as "a worker hung" instead of hanging the
   run.
2. a body leases the way an emitted plan does - `_lease` pops `_idle` and, on `IndexError`, calls `reserve()`
   and builds unless an idle object was served - and gives the object back with `put_back`; `_OutTracker`
   counts the objects out under its own lock and keeps the peak.
3. the assertions are the pool's invariants under contention: no body raised (limited_quantity's refusals are
   caught and counted), the peak out and `count` stay within the limit, `count == idle_count` once everything
   is back, six waiters woken by `cleanup()` raise the torn-down error, and no object is held by two leases at
   once. The release registry's stress file starts its workers the same way, behind one barrier with a join
   timeout. A ninth thread changing the pool's limit between 3 and 5, 200 times, against eight leasers (its own
   barrier of nine, the same join timeout) leaves the count equal to the objects built and not destroyed, every
   one idle and never more than 5 (0.2.8254).
   EVIDENCE:
   - tests/unit/melder/aether/conduit/creations/test_managed_spell_quantity_multithreaded.py:77-124
   - tests/unit/melder/aether/conduit/creations/test_managed_spell_quantity_multithreaded.py:127-238
   - tests/unit/melder/aether/conduit/creations/test_managed_spell_quantity_multithreaded.py:241-311
   - tests/unit/melder/aether/conduit/creations/test_release_managed_spell_multithreaded.py:94-122

### Flow: Cached Terminal State Round Trip
1. `_record_world` configures hosted Nexus/MR, records lifecycle acts and seals/flushes a checkpoint.
2. `_terminal_name_fixture` verifies real major-5 JSON and chronology, adapting only the terminal
   spelling when legacy input is requested.
3. `_reboot_world` tears down normally and boots a fresh world with test references rebound.
4. Public `reload_cached_checkpoint` applies record admission; `load_checkpoint` selects the real driver.
5. Assertions check the plan, no rebuilt terminal roots, exact shortfalls and unconfigured fresh hosts;
   live-state controls check rebuilt configuration and research organization.

### Flow: One Active Spell Per Address World
1. the integration module's autouse fixture calls `reset_address_world` before and after each test: the
   utility system, Nexus, Crystallizer and Aether are reset, and a fresh Aether is bound to `Spellbook._aether`
   and `Conduit._aether` (the graft module uses the restore module's reset and cache-root fixtures instead).
2. the `shape` fixture runs the test once per `address_shape_labels()` - S-category, S-protocol,
   S-protocol-homonym, N-scope, N-case - each an `AddressShape` of three classes at one normalized address.
3. `AddressWorld.book(frame)` builds a Book on frame `addr-<frame>`, settling the frame dynamic with caching off
   on its first Book (`finalized=True` freezes the configuration first, for the recorded lane); `conjure` and
   `adopt` keep each root for teardown, and `retire` cleans one early.
4. the test binds X with `shape.bind`, tries Y on the path under test - a bind, `shape.stage`, a scan, a notch,
   an index move, a transfer, a contract, a link, a graft - and asserts the refusal's text.
5. `active_ids_at` reads every live Book's public `spells` map and `claim` the frame's lookup: X alone is active
   at the address, holds its claim and is what `shape.meld` builds - by spellframe for the S shapes, by the
   SpellName "Report" for the N shapes - `letter` naming the built object by its tag.
6. the `world` fixture's teardown cleans the roots last first, then the Books; a failing cleanup fails the test.
   EVIDENCE:
   - tests/_one_active_spell_per_address_support.py:157-301
   - tests/_one_active_spell_per_address_support.py:359-522
   - tests/integration/melder/aether/conduit/test_one_active_spell_per_address_integration.py:65-141
   - tests/integration/melder/crystallizer/test_graft_refuses_an_address_the_host_frame_serves_integration.py:56-108


## C1 Code Map (Core)
- path: `tests/unit/melder/spellbook/bind/test_lifetime_enums_strenum_657.py`
  start_line: 1
  end_line: 62
  loc: 62
  verified_at: 2026-11-02T12:10:12Z
- path: `tests/component/melder/aether/conduit/test_transaction_type_compatibility_657.py`
  start_line: 1
  end_line: 207
  loc: 207
  verified_at: 2026-11-02T12:02:57Z
- path: `tests/unit/melder/spellbook/spell_compiler/test_socket_kind_strenum_657.py`
  start_line: 1
  end_line: 129
  loc: 129
  verified_at: 2026-11-02T12:02:57Z
- path: `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_state_strenum_657.py`
  start_line: 1
  end_line: 85
  loc: 85
  verified_at: 2026-11-23T10:55:43Z
  note: SpellState's names, legacy numbers and old pickles; since 0.2.8316 it pins `late_bind_in_progress`
    declared after the numeric era's members, with no number (#330; it read 75).
- path: `tests/unit/melder/aether/dev_ops/change_control_manager/test_devops_transaction_type_strenum_657.py`
  start_line: 1
  end_line: 225
  loc: 225
  verified_at: 2026-12-14T21:39:03Z
  note: exact DevOps transaction names and old contracts; since 0.2.8334 (C15 of #209; it read 214, and 223 on
    0.2.8333's tree) its structural-gate cases pin that no spelling of BIND or NOTCH runs the phases (8 tests).
- path: `tests/unit/melder/aether/aetheric_mediator/test_claim_mode_strenum_657.py`
  start_line: 1
  end_line: 96
  loc: 96
  verified_at: 2026-11-02T12:02:57Z
- path: `tests/unit/melder/aether/aetheric_mediator/test_transaction_type_strenum_657.py`
  start_line: 1
  end_line: 106
  loc: 106
  verified_at: 2026-11-08T14:40:42Z
- path: `tests/unit/melder/aether/conduit/conduit_ward/contract/test_contract_enums_strenum_657.py`
  start_line: 1
  end_line: 76
  loc: 76
  verified_at: 2026-11-08T14:40:42Z
- path: `tests/unit/melder/aether/conduit/conduit_ward/test_permission_policy_strenum_657.py`
  start_line: 1
  end_line: 73
  loc: 73
  verified_at: 2026-11-08T14:40:42Z
- path: `tests/unit/melder/aether/dev_ops/change_control_manager/test_devops_claim_mode_strenum_657.py`
  start_line: 1
  end_line: 98
  loc: 98
  verified_at: 2026-11-08T14:40:42Z
- path: `tests/unit/melder/aether/dev_ops/incident_manager/test_incident_enums_strenum_657.py`
  start_line: 1
  end_line: 75
  loc: 75
  verified_at: 2026-12-15T23:02:21Z
- path: `tests/unit/melder/aether/dev_ops/spell_system_states/test_change_reason_strenum_657.py`
  start_line: 1
  end_line: 74
  loc: 74
  verified_at: 2026-11-08T14:40:42Z
- path: `tests/unit/melder/spellbook/spell_crafter/dag/test_target_kind_strenum_657.py`
  start_line: 1
  end_line: 48
  loc: 48
  verified_at: 2026-11-08T14:40:42Z
- path: `tests/unit/melder/spellbook/spell_crafter/spell_examiner/profiles/test_binding_kind_strenum_657.py`
  start_line: 1
  end_line: 68
  loc: 68
  verified_at: 2026-11-08T14:40:42Z
- path: `tests/unit/melder/spellbook/spell_crafter/spell_examiner/spell_requirements_finder/test_parameter_di_shape_strenum_657.py`
  start_line: 1
  end_line: 127
  loc: 127
  verified_at: 2026-11-08T14:40:42Z
- path: `tests/unit/melder/spellbook/spell_crafter/system/test_diagnostic_severity_strenum_657.py`
  start_line: 1
  end_line: 47
  loc: 47
  verified_at: 2026-11-08T14:40:42Z
- path: `tests/unit/melder/spellbook/test_spell_type_strenum_657.py`
  start_line: 1
  end_line: 47
  loc: 47
  verified_at: 2026-11-08T14:40:42Z
- path: `tests/integration/melder/crystallizer/test_system_state_strenum_657.py`
  start_line: 1
  end_line: 120
  loc: 120
  verified_at: 2026-11-08T14:40:42Z
- path: `tests/integration/melder/spellbook/test_socket_cache_strenum_657.py`
  start_line: 1
  end_line: 85
  loc: 85
  verified_at: 2026-11-08T14:40:42Z
- path: `tests/integration/melder/crystallizer/test_crystallizer_restore_integration.py`
  start_line: 1
  end_line: 3153
  loc: 3153
  verified_at: 2026-11-01T23:26:56Z
- path: `tests/integration/melder/crystallizer/test_restore_spellframe_kind_integration.py`
  start_line: 1
  end_line: 283
  loc: 283
  verified_at: 2026-11-01T23:26:56Z
- path: `tests/unit/melder/aether/test_nexus_rift_enum_strings_657.py`
  start_line: 1
  end_line: 127
  loc: 127
  verified_at: 2026-11-01T23:26:08Z
- path: `tests/unit/melder/aether/test_nexus_configuration_enums_657.py`
  start_line: 1
  end_line: 110
  loc: 110
  verified_at: 2026-11-01T23:26:08Z
- path: `tests/integration/melder/crystallizer/test_nexus_config_enum_persistence_657.py`
  start_line: 1
  end_line: 98
  loc: 98
  verified_at: 2026-11-01T23:26:08Z
- path: `tests/unit/melder/spellbook/spellframe_kind/test_spellframe_kind_strenum_657.py`
  start_line: 1
  end_line: 117
  loc: 117
  verified_at: 2026-11-01T23:26:08Z
- path: `tests/unit/melder/mutation_research/research_set/test_research_enum_strings_657.py`
  start_line: 1
  end_line: 179
  loc: 179
  verified_at: 2026-11-01T23:26:08Z
- path: `tests/unit/melder/aether/aetheric_mediator/test_participation_enum_strings_657.py`
  start_line: 1
  end_line: 114
  loc: 114
  verified_at: 2026-11-01T23:26:08Z
- path: `tests/unit/melder/aether/aetheric_mediator/test_session_enum_strings_657.py`
  start_line: 1
  end_line: 170
  loc: 170
  verified_at: 2026-11-01T23:26:08Z
- path: `tests/unit/melder/aether/aetheric_mediator/test_scope_prefix_strings_657.py`
  start_line: 1
  end_line: 101
  loc: 101
  verified_at: 2026-11-01T23:26:08Z
- path: `tests/unit/melder/aether/aetheric_mediator/test_admission_reason_strings_657.py`
  start_line: 1
  end_line: 112
  loc: 112
  verified_at: 2026-11-02T12:02:57Z
- path: `tests/unit/melder/utilities/helpers/test_general_helpers.py`
  start_line: 1
  end_line: 204
  loc: 204
  verified_at: 2026-11-01T13:44:23Z

- path: `tests/unit/melder/test_cleaned_enum_contracts_656.py`
  start_line: 1
  end_line: 76
  loc: 76
  verified_at: 2026-11-02T12:02:57Z

- path: `tests/integration/melder/crystallizer/test_cleaned_record_names_656.py`
  start_line: 1
  end_line: 170
  loc: 170
  verified_at: 2026-11-01T13:44:23Z
- path: `tests/unit/melder/test_cleaned_strenum_657.py`
  start_line: 1
  end_line: 78
  loc: 78
  verified_at: 2026-11-08T14:40:42Z
- path: `tests/unit/melder/aether/test_conduit_cloud.py`
  start_line: 1
  end_line: 667
  loc: 667
  verified_at: 2026-10-19T23:18:53Z
  note: Cloud lifecycle/discovery and cluster admission, including callback progress and failed-registration retry.
- path: `tests/integration/melder/aether/test_aether_integration_cluster_transactions_concurrency.py`
  start_line: 1
  end_line: 495
  loc: 495
  verified_at: 2026-10-19T23:18:53Z
  note: ten cluster concurrency cases, including natural and forced same-conduit admission schedules.
- path: `tests/unit/melder/aether/aetheric_mediator/test_aetheric_mediator_unit.py`
  start_line: 1
  end_line: 1148
  loc: 1148
  verified_at: 2026-11-01T23:26:08Z
  note: mediator contracts including owner-driven cleanup, owned records and public use-after-clean guards.

- path: `tests/integration/melder/spellbook/test_spellbook_qualified_same_name_regressions.py`
  start_line: 1
  end_line: 131
  loc: 131
  verified_at: 2026-09-28T01:11:03Z
  note: frame-isolated automatic/dynamic qualified-name regressions and real collision controls.

Core is the DEDUPLICATED UNION OF EVERY `Key Files (C1)` LIST in the catalogs
above: 362 paths, recounted on 2026-11-09 at 0.2.8301 and equal to the records below (it read 359 before the
two Rift gate modules and `test_rift_gate.py` joined then; 324 before the follow-up pass of 2026-11-08 added 30,
354 before the two FrameLink unit files of GitHub #271, 356 before the Rift race module of GitHub #274, and 357
before #274's agents-and-teardown module and the Nexus orchestration unit file joined at 0.2.8292). The
0.2.8276 baseline recorded 300 explicitly mapped paths, including three native enum/cache contract
surfaces; the compatibility-test paths added after it, without a recount, made 317 before the
2026-11-08 pass added seven. Change a component's key files and this set follows; if the two ever disagree,
this section is wrong, not the catalog.

WHAT COUNTS AS A KEY FILE ON THIS SIDE. A test component's key files are its
HARNESS AND SUPPORT SURFACES - conftests, benches, mock packages, shared
builders - not every `test_*.py` module beneath it. The 994 test modules of the
three CI tiers (recounted 2026-12-22 at 0.2.8347, with its one new module; 993 recounted 2026-12-22 at 0.2.8346,
with its three new modules; 990 recounted 2026-12-20 at
0.2.8345, with its five new modules; 985 recounted 2026-12-20 at
0.2.8344, with its one new module; 984 recounted 2026-12-20 at 0.2.8343,
with its one new module; 983 recounted 2026-12-19 at 0.2.8341,
with its two new modules; 981 recounted 2026-12-19 at 0.2.8340,
with its two new modules; 979 recounted 2026-12-17 at 0.2.8338,
with its three new modules; 924 recounted 2026-11-09 at 0.2.8301;
922 before the two Rift gate modules, 921 before the Rift
agents-and-teardown module, 920 before the Rift race module; 880 on 2026-11-01) and the 33
experimentation modules are
the component's CONTENT;
they are counted in each entry rather than cited, because a
core set that lists the entire tree is not a set anyone can verify, which is the
whole reason the contract narrows it.

Every range was RE-MEASURED from disk on 2026-09-26 (first measured 2026-08-02);
each entry's `verified_at` is the pass that measured it. THIS SIDE HAS NO GRAPH TO JOIN
AGAINST - `src_graph_index.md` is built from the source tree, so nothing will
ever tell you a test path here has rotted. Existence is checked explicitly and
ranges are remeasured every pass rather than carried forward.

The previous version of this section was a bare 18-path list titled
`C1 Code Map (Key Paths)`: no ranges, no LOC, no timestamps, a DIRECTORY entry
that cannot be remeasured, and it was NOT the union of the Key Files lists.


- path: `tests/conftest.py`
  start_line: 1
  end_line: 22
  loc: 22
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/_frame_posture_test_support.py`
  start_line: 1
  end_line: 263
  loc: 263
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/_codegen_system_support.py`
  start_line: 1
  end_line: 254
  loc: 254
  verified_at: 2026-11-08T12:43:38Z
  note: remeasured 2026-11-08 (it read 248): its builders take `static_only_denied_builtin_names` (2026-10-25).
- path: `tests/_nexus_viewer_matrix_support.py`
  start_line: 1
  end_line: 654
  loc: 654
  verified_at: 2026-11-09T11:20:47Z
- path: `tests/_annotation_audit_support.py`
  start_line: 1
  end_line: 628
  loc: 628
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/_spell_identity_test_support.py`
  start_line: 1
  end_line: 46
  loc: 46
  verified_at: 2026-10-18T23:13:06Z
  note: `version_of`: a version of a class - same name, qualname and module, other class-level values - for tests that
    need a second registration of one class (0.2.8257).
- path: `tests/_cleanup_recheck_support.py`
  start_line: 1
  end_line: 259
  loc: 259
  verified_at: 2026-11-08T12:43:38Z
  note: `CleanupRecheckLock` and `CleanupRecheckHandshake`: the two `cleanup()` callers of the 34 two-caller
    cleanup-recheck tests (32 until GitHub #271), ordered by events, never by timing (GitHub #269).
- path: `tests/_one_active_spell_per_address_support.py`
  start_line: 1
  end_line: 541
  loc: 541
  verified_at: 2026-11-08T14:40:42Z
  note: `AddressShape`, five ways three spells claim one address, and `AddressWorld`, the dynamic-frame Books and
    roots of one test, torn down roots first (0.2.8279-0.2.8280; catalogued 2026-11-08).
- path: `tests/unit/melder/test_annotation_integrity.py`
  start_line: 1
  end_line: 224
  loc: 224
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/spellbook/compiler_test_helpers.py`
  start_line: 1
  end_line: 283
  loc: 283
  verified_at: 2026-12-22T19:07:23Z
- path: `tests/component/melder/spellbook/spell_compiler_runtime_test_support.py`
  start_line: 1
  end_line: 114
  loc: 114
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/aether/rift/static_rift_json_testbench_support.py`
  start_line: 1
  end_line: 606
  loc: 606
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/aether/rift/capability_rift_json_testbench_support.py`
  start_line: 1
  end_line: 487
  loc: 487
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/experimentation/unittest_synthetic_module_edge_cases_testbench.py`
  start_line: 1
  end_line: 868
  loc: 868
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/experimentation/physical_to_synthetic_module_swap_semantics_testbench.py`
  start_line: 1
  end_line: 920
  loc: 920
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/aether/conduit/conftest.py`
  start_line: 1
  end_line: 445
  loc: 445
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/spellbook/spell_compiler/support/compiler_test_support.py`
  start_line: 1
  end_line: 55
  loc: 55
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/INFO.MD`
  start_line: 1
  end_line: 17
  loc: 17
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/aether/rift/codegen_rift_json_testbench_support.py`
  start_line: 1
  end_line: 443
  loc: 443
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/live_sim/bootstrap.py`
  start_line: 1
  end_line: 375
  loc: 375
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/live_sim/conftest.py`
  start_line: 1
  end_line: 28
  loc: 28
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/live_sim/interfaces/protocols.py`
  start_line: 1
  end_line: 34
  loc: 34
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/live_sim/mini_application/application.py`
  start_line: 1
  end_line: 132
  loc: 132
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/__init__.py`
  start_line: 1
  end_line: 3
  loc: 3
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/api/__init__.py`
  start_line: 1
  end_line: 3
  loc: 3
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/api/feature.py`
  start_line: 1
  end_line: 15
  loc: 15
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/api/surface.py`
  start_line: 1
  end_line: 13
  loc: 13
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/branch/__init__.py`
  start_line: 1
  end_line: 3
  loc: 3
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/branch/aggregate.py`
  start_line: 1
  end_line: 15
  loc: 15
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/branch/leaf_a.py`
  start_line: 1
  end_line: 15
  loc: 15
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/branch/leaf_b.py`
  start_line: 1
  end_line: 15
  loc: 15
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/deep/__init__.py`
  start_line: 1
  end_line: 3
  loc: 3
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/deep/level1/__init__.py`
  start_line: 1
  end_line: 3
  loc: 3
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/deep/level1/level2/__init__.py`
  start_line: 1
  end_line: 3
  loc: 3
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/deep/level1/level2/provider.py`
  start_line: 1
  end_line: 15
  loc: 15
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/deep/level1/provider.py`
  start_line: 1
  end_line: 13
  loc: 13
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/nested/__init__.py`
  start_line: 1
  end_line: 3
  loc: 3
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/nested/provider.py`
  start_line: 1
  end_line: 15
  loc: 15
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/nested/reexport.py`
  start_line: 1
  end_line: 7
  loc: 7
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/root.py`
  start_line: 1
  end_line: 21
  loc: 21
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_api_feature.py`
  start_line: 1
  end_line: 13
  loc: 13
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_api_surface.py`
  start_line: 1
  end_line: 13
  loc: 13
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_branch.py`
  start_line: 1
  end_line: 15
  loc: 15
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_deep.py`
  start_line: 1
  end_line: 15
  loc: 15
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_duplicate.py`
  start_line: 1
  end_line: 17
  loc: 17
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_multibranch.py`
  start_line: 1
  end_line: 17
  loc: 17
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_package_import.py`
  start_line: 1
  end_line: 13
  loc: 13
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_reexport.py`
  start_line: 1
  end_line: 15
  loc: 15
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/root_with_synthetic.py`
  start_line: 1
  end_line: 22
  loc: 22
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_demo_pkg/shared.py`
  start_line: 1
  end_line: 15
  loc: 15
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/crystallizer/spell_crystal_harness.py`
  start_line: 1
  end_line: 779
  loc: 779
  verified_at: 2026-10-18T23:13:06Z
  note: Rewritten for S1 and S2 (0.2.8257-0.2.8258).
- path: `tests/mocks/crystallizer/synthetic_module_harness.py`
  start_line: 1
  end_line: 531
  loc: 531
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/spellbook/contract_classes.py`
  start_line: 1
  end_line: 425
  loc: 425
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/spellbook/core_classes.py`
  start_line: 1
  end_line: 245
  loc: 245
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/spellbook/deep_layers.py`
  start_line: 1
  end_line: 1255
  loc: 1255
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/spellbook/factories.py`
  start_line: 1
  end_line: 174
  loc: 174
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/spellbook/protocols.py`
  start_line: 1
  end_line: 74
  loc: 74
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/spellbook/scan_bind_module_bad_metadata.py`
  start_line: 1
  end_line: 28
  loc: 28
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/spellbook/scan_bind_module_core.py`
  start_line: 1
  end_line: 98
  loc: 98
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/spellbook/scan_bind_module_duplicate.py`
  start_line: 1
  end_line: 59
  loc: 59
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/spellbook/scan_bind_module_empty.py`
  start_line: 1
  end_line: 25
  loc: 25
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/spellbook/scan_bind_module_lambda.py`
  start_line: 1
  end_line: 42
  loc: 42
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/spellbook/scan_bind_module_lambda_invalid.py`
  start_line: 1
  end_line: 14
  loc: 14
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/spellbook/scan_bind_module_reexport.py`
  start_line: 1
  end_line: 8
  loc: 8
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/mocks/spellbook/scan_bind_module_wrapped.py`
  start_line: 1
  end_line: 123
  loc: 123
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/aether/rift/test_static_rift_json_testbench_integration.py`
  start_line: 1
  end_line: 935
  loc: 935
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/aether/rift/test_capability_rift_json_testbench_integration.py`
  start_line: 1
  end_line: 1148
  loc: 1148
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/aether/test_nexus.py`
  start_line: 1
  end_line: 6423
  loc: 6423
  verified_at: 2026-12-17T13:28:08Z
- path: `tests/unit/melder/aether/test_root_configuration_value_snapshots.py`
  start_line: 1
  end_line: 197
  loc: 197
  verified_at: 2026-09-30T00:31:41Z
- path: `tests/unit/melder/aether/test_configuration_read_accessors.py`
  start_line: 1
  end_line: 80
  loc: 80
  verified_at: 2026-10-01T10:23:50Z
- path: `tests/unit/melder/aether/test_rift_runtime_contracts.py`
  start_line: 1
  end_line: 458
  loc: 458
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/aether/test_workstation.py`
  start_line: 1
  end_line: 282
  loc: 282
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/aether/test_command_system_direct.py`
  start_line: 1
  end_line: 477
  loc: 477
  verified_at: 2026-10-15T22:33:31Z
- path: `tests/unit/melder/crystallizer/test_crystallizer.py`
  start_line: 1
  end_line: 206
  loc: 206
  verified_at: 2026-10-18T23:13:06Z
  note: Rewritten for S1 and S2 (0.2.8257-0.2.8258).
- path: `tests/unit/melder/crystallizer/test_crystallizer_configuration.py`
  start_line: 1
  end_line: 124
  loc: 124
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/crystallizer/test_spell_crystal.py`
  start_line: 1
  end_line: 484
  loc: 484
  verified_at: 2026-10-15T22:33:31Z
- path: `tests/unit/melder/crystallizer/test_synthetic_module.py`
  start_line: 1
  end_line: 428
  loc: 428
  verified_at: 2026-10-25T12:02:52Z
- path: `tests/unit/melder/crystallizer/crystal_loader_system/test_restore_spell_id_regime.py`
  start_line: 1
  end_line: 234
  loc: 234
  verified_at: 2026-09-30T18:35:14Z
- path: `tests/unit/melder/crystallizer/crystal_analysis/test_custody_boundary_characterization.py`
  start_line: 1
  end_line: 344
  loc: 344
  verified_at: 2026-11-16T12:26:27Z
  note: custody classification, descent and retention around a nested virtual environment, which the environment
    wins since 0.2.8302; roots never grant import.
- path: `tests/unit/melder/crystallizer/crystal_analysis/test_crystal_analyzer_pass_dedup.py`
  start_line: 1
  end_line: 285
  loc: 285
  verified_at: 2026-11-17T10:34:56Z
  note: one analysis pass resolves and classifies each module once (#327); the next pass reuses the answers,
    and a new analysis of the unchanged world copies the kept world (#331).
- path: `tests/unit/melder/crystallizer/crystal_analysis/test_module_answer_cache.py`
  start_line: 1
  end_line: 1153
  loc: 1153
  verified_at: 2026-11-17T12:31:06Z
  note: analyses reuse module paths, custody kinds, facts, roots, provenance, whole worlds and import-edge
    answers across binds; in-memory guards, reloads, residuals and the heap load order (#331).
- path: `tests/unit/melder/mutation_research/research_set/test_research_set_lazy_ring.py`
  start_line: 1
  end_line: 191
  loc: 191
  verified_at: 2026-11-17T12:31:06Z
  note: appends mark the undo ring stale; organizing verbs and ring reads mint first; an append describes
    only its own node (#331, 0.2.8306).
- path: `tests/unit/melder/mutation_research/test_mutation_research_twin_views.py`
  start_line: 1
  end_line: 203
  loc: 203
  verified_at: 2026-11-17T12:31:06Z
  note: the twin emitted from composition views equals a fresh description and outlives restore and
    cleanup (#331, 0.2.8306).
- path: `tests/unit/melder/mutation_research/test_mutation_research_root.py`
  start_line: 1
  end_line: 994
  loc: 994
  verified_at: 2026-10-19T00:01:11Z
  note: Remeasured (it had drifted).
- path: `tests/unit/melder/mutation_research/test_mutation_research_root_matrix.py`
  start_line: 1
  end_line: 138
  loc: 138
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/spellbook/test_spellbook.py`
  start_line: 1
  end_line: 5849
  loc: 5849
  verified_at: 2026-12-16T11:10:08Z
  note: remeasured 2026-11-08 (it read 5605): the lanes of 0.2.8276 onward added cases this map does not
    describe yet. Since 0.2.8335 (#372; it read 5668) three tests cover the bind-window record and the flag's
    two writers, and since 0.2.8336 (C14 of #209; it read 5801) two cover a reactivated copy's announcement
    (Subcomponent: Spellbook Runtime And Binding Unit Cluster).
- path: `tests/unit/melder/spellbook/test_spell.py`
  start_line: 1
  end_line: 1583
  loc: 1583
  verified_at: 2026-11-30T16:37:25Z
- path: `tests/unit/melder/spellbook/test_spell_constructor_introspection.py`
  start_line: 1
  end_line: 53
  loc: 53
  verified_at: 2026-10-19T21:51:02Z
  note: VALUE-format constructor reflection and retained Mock/MagicMock specification contracts.
- path: `tests/unit/melder/spellbook/test_scan_bind.py`
  start_line: 1
  end_line: 334
  loc: 334
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/spellbook/test_scan_bind_option_parity.py`
  start_line: 1
  end_line: 770
  loc: 770
  verified_at: 2026-10-15T22:33:31Z
  note: scan_bind decoration contract, parity with direct bind and own-declaration discovery (0.2.8228).
- path: `tests/unit/melder/spellbook/test_spellbinder.py`
  start_line: 1
  end_line: 432
  loc: 432
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/spellbook/test_cache_runtime_verification.py`
  start_line: 1
  end_line: 843
  loc: 843
  verified_at: 2026-10-25T11:55:34Z
  note: Rewritten for S1 and S2 (0.2.8257-0.2.8258). The refused-save tests joined it (2026-10-24).
- path: `tests/unit/melder/spellbook/configuration/test_configuration.py`
  start_line: 1
  end_line: 610
  loc: 610
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/spellbook/bind/test_bind.py`
  start_line: 1
  end_line: 1608
  loc: 1608
  verified_at: 2026-10-18T23:13:06Z
  note: Rewritten for S1 and S2 (0.2.8257-0.2.8258).
- path: `tests/unit/melder/spellbook/bind/test_spell_index.py`
  start_line: 1
  end_line: 296
  loc: 296
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/spellbook/spell_compiler/test_spell_compiler_system.py`
  start_line: 1
  end_line: 444
  loc: 444
  verified_at: 2026-12-22T19:07:23Z
- path: `tests/unit/melder/spellbook/spell_crafter/system/test_resolution_run_artifacts.py`
  start_line: 1
  end_line: 96
  loc: 96
  verified_at: 2026-12-22T19:07:23Z
  note: `ResolutionRunArtifacts`: what a whole-Book run owns, hands over and ends (0.2.8346, #384; 5 tests).
- path: `tests/unit/melder/spellbook/spell_compiler/test_spell_compiler.py`
  start_line: 1
  end_line: 160
  loc: 160
  verified_at: 2026-12-22T19:07:23Z
- path: `tests/unit/melder/spellbook/spell_compiler/phases/test_compiler_phase_1.py`
  start_line: 1
  end_line: 147
  loc: 147
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/spellbook/spell_compiler/phases/test_shared_compiler_executions.py`
  start_line: 1
  end_line: 65
  loc: 65
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/spellbook/spell_crafter/validation/test_validation_system.py`
  start_line: 1
  end_line: 1314
  loc: 1314
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/spellbook/spell_crafter/dag/test_dag_index.py`
  start_line: 1
  end_line: 55
  loc: 55
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/spellbook/spell_crafter/system/test_spell_system_validation_system.py`
  start_line: 1
  end_line: 790
  loc: 790
  verified_at: 2026-12-15T23:02:21Z
- path: `tests/component/melder/aether/test_frame_descriptor_manager_component.py`
  start_line: 1
  end_line: 156
  loc: 156
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/aether/test_frame_acl_component.py`
  start_line: 1
  end_line: 74
  loc: 74
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/aether/test_nexus_viewer_extended_surface_component_matrix.py`
  start_line: 1
  end_line: 188
  loc: 188
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/aether/conduit/test_conduit_component_scope_exit_dispose.py`
  start_line: 1
  end_line: 394
  loc: 394
  verified_at: 2026-09-27T23:41:28Z
- path: `tests/component/melder/aether/conduit/test_spellspace_component_lease_release.py`
  start_line: 1
  end_line: 317
  loc: 317
  verified_at: 2026-09-27T23:41:28Z
- path: `tests/component/melder/aether/test_aether_sealed_regime_guard_component.py`
  start_line: 1
  end_line: 121
  loc: 121
  verified_at: 2026-09-30T00:31:41Z
- path: `tests/component/melder/aether/test_nexus_active_reconfiguration_guard_component.py`
  start_line: 1
  end_line: 160
  loc: 160
  verified_at: 2026-09-30T00:31:41Z
- path: `tests/component/melder/aether/test_aether_spell_id_regime_property_component.py`
  start_line: 1
  end_line: 88
  loc: 88
  verified_at: 2026-09-30T18:35:14Z
- path: `tests/component/melder/aether/conduit/test_conduit_component_injected_provider_direct_meld.py`
  start_line: 1
  end_line: 295
  loc: 295
  verified_at: 2026-11-08T12:43:38Z
  note: remeasured 2026-11-08 (it read 286) after the 0.2.8278 class-lookup lane edited it.
- path: `tests/component/melder/aether/conduit/test_kernel_pool_elastic_retention.py`
  start_line: 1
  end_line: 183
  loc: 183
  verified_at: 2026-10-14T18:24:30Z
- path: `tests/component/melder/aether/conduit/test_conduit_component_many_child_belongs_to_the_scope_that_built_it.py`
  start_line: 1
  end_line: 523
  loc: 523
  verified_at: 2026-10-25T13:29:00Z
- path: `tests/component/melder/crystallizer/test_spell_crystal_component.py`
  start_line: 1
  end_line: 135
  loc: 135
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/crystallizer/test_synthetic_module_component.py`
  start_line: 1
  end_line: 163
  loc: 163
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/mutation_research/test_mutation_research_root_component.py`
  start_line: 1
  end_line: 159
  loc: 159
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/spellbook/test_spellbook_component_bind.py`
  start_line: 1
  end_line: 575
  loc: 575
  verified_at: 2026-10-18T23:13:06Z
  note: Rewritten for S1 and S2 (0.2.8257-0.2.8258).
- path: `tests/component/melder/spellbook/test_spellbook_component_configuration.py`
  start_line: 1
  end_line: 408
  loc: 408
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/spellbook/test_spellbook_component_configuration_core.py`
  start_line: 1
  end_line: 251
  loc: 251
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/spellbook/test_spellbook_component_contracts.py`
  start_line: 1
  end_line: 752
  loc: 752
  verified_at: 2026-10-16T21:54:02Z
- path: `tests/component/melder/spellbook/test_spellbook_component_spell_index.py`
  start_line: 1
  end_line: 46
  loc: 46
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/spellbook/test_spellbook_component_spellbook.py`
  start_line: 1
  end_line: 1739
  loc: 1739
  verified_at: 2026-12-15T23:02:21Z
- path: `tests/component/melder/spellbook/test_spellbook_component_caching_system.py`
  start_line: 1
  end_line: 675
  loc: 675
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/spellbook/test_spell_compiler_component_system.py`
  start_line: 1
  end_line: 810
  loc: 810
  verified_at: 2026-12-22T19:07:23Z
- path: `tests/component/melder/spellbook/test_spellbook_component_resolution_run_ends_its_results.py`
  start_line: 1
  end_line: 163
  loc: 163
  verified_at: 2026-12-22T19:07:23Z
  note: a whole-Book run cleans its index and the blueprints no spell keeps, on success and on failure
    (0.2.8346, #384; 2 tests; written failing first).
- path: `tests/component/melder/spellbook/spell_compiler/test_spell_codegen_pipeline_component.py`
  start_line: 1
  end_line: 157
  loc: 157
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/spellbook/spell_compiler/test_generalized_cache_creation_component.py`
  start_line: 1
  end_line: 76
  loc: 76
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/spellbook/spell_crafter/system/test_spellbook_component_spell_system.py`
  start_line: 1
  end_line: 292
  loc: 292
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/spellbook/spell_crafter/dag/test_spellbook_component_dag_local_frame.py`
  start_line: 1
  end_line: 231
  loc: 231
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/spellbook/spell_crafter/validation/test_spellbook_component_validation_system.py`
  start_line: 1
  end_line: 324
  loc: 324
  verified_at: 2026-09-30T00:32:11Z
- path: `tests/integration/melder/aether/test_nexus_frame_surface_projection_integration.py`
  start_line: 1
  end_line: 215
  loc: 215
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/aether/test_nexus_viewer_extended_surface_integration_matrix.py`
  start_line: 1
  end_line: 620
  loc: 620
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/aether/test_frame_acl_chain_integration.py`
  start_line: 1
  end_line: 283
  loc: 283
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/aether/test_aether_named_lesser_lookup.py`
  start_line: 1
  end_line: 145
  loc: 145
  verified_at: 2026-09-27T11:46:59Z
- path: `tests/integration/melder/aether/test_aether_frame_lookups.py`
  start_line: 1
  end_line: 275
  loc: 275
  verified_at: 2026-10-01T10:23:50Z
- path: `tests/integration/melder/aether/test_codegen_core_boundary_integration.py`
  start_line: 1
  end_line: 544
  loc: 544
  verified_at: 2026-10-25T10:33:09Z
  note: codegen import gate - a __import__ call or bare reference refused wherever an import list applies,
    with a runtime __import__ wrapper checking each root (D-11, 0.2.8271); every profile's file posture
    (open, io, os, pathlib; the no-projection default); and melder's import gate.
- path: `tests/integration/melder/aether/test_codegen_materialize_boundary_integration.py`
  start_line: 1
  end_line: 259
  loc: 259
  verified_at: 2026-10-25T12:02:52Z
  note: materialize_codegen's name gate (loaded, core, stdlib and installed names refused under safe, hybrid
    and full_access), the failure path's restore, the materialize_modules rules and the room's builtins (D-20).
- path: `tests/integration/melder/crystallizer/test_spell_crystal_integration.py`
  start_line: 1
  end_line: 215
  loc: 215
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/crystallizer/test_restore_sealed_aether_regime_integration.py`
  start_line: 1
  end_line: 121
  loc: 121
  verified_at: 2026-09-30T00:31:41Z
- path: `tests/integration/melder/crystallizer/test_restore_over_active_nexus_integration.py`
  start_line: 1
  end_line: 136
  loc: 136
  verified_at: 2026-09-30T00:31:41Z
- path: `tests/integration/melder/crystallizer/test_crystallizer_aether_twin_integration.py`
  start_line: 1
  end_line: 145
  loc: 145
  verified_at: 2026-09-30T18:35:14Z
- path: `tests/integration/melder/crystallizer/test_restore_per_frame_spell_worlds_integration.py`
  start_line: 1
  end_line: 306
  loc: 306
  verified_at: 2026-10-25T11:55:34Z
  note: Rewritten for one binding per index (0.2.8273).
- path: `tests/integration/melder/crystallizer/test_recorded_leaf_source_read_integration.py`
  start_line: 1
  end_line: 221
  loc: 221
  verified_at: 2026-10-10T11:47:06Z
  note: recorded site-package leaves read from the live disk by source_view and research_source, no drift verdict.
- path: `tests/integration/melder/crystallizer/test_synthetic_module_integration.py`
  start_line: 1
  end_line: 142
  loc: 142
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/mutation_research/test_mutation_research_root_integration.py`
  start_line: 1
  end_line: 251
  loc: 251
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/mutation_research/test_research_lane_runtime_isolation_integration.py`
  start_line: 1
  end_line: 115
  loc: 115
  verified_at: 2026-10-10T11:47:06Z
  note: an anchored lane and its versions leave the running selection, residency and meld result unchanged.
- path: `tests/integration/melder/spellbook/test_spellbook_integration_core.py`
  start_line: 1
  end_line: 1459
  loc: 1459
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/spellbook/test_spellbook_integration_scan_bind.py`
  start_line: 1
  end_line: 522
  loc: 522
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/spellbook/test_spellbook_integration_resolution_contract.py`
  start_line: 1
  end_line: 1970
  loc: 1970
  verified_at: 2026-10-15T22:33:31Z
- path: `tests/integration/melder/spellbook/test_spellbook_integration_public_api.py`
  start_line: 1
  end_line: 259
  loc: 259
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/spellbook/test_spellbook_integration_spell_crafter.py`
  start_line: 1
  end_line: 976
  loc: 976
  verified_at: 2026-12-22T19:07:23Z
- path: `tests/integration/melder/spellbook/test_spell_compiler_system_integration.py`
  start_line: 1
  end_line: 587
  loc: 587
  verified_at: 2026-09-26T22:11:36Z

- path: `tests/unit/melder/spellbook/spell_compiler/shared_assets/test_site_plan_lowering.py`
  start_line: 1
  end_line: 1473
  loc: 1473
  verified_at: 2026-10-25T13:29:00Z
- path: `tests/component/melder/spellbook/test_spellbook_component_override_key_set_plans.py`
  start_line: 1
  end_line: 476
  loc: 476
  verified_at: 2026-09-26T22:11:36Z
- path: `pyproject.toml`
  start_line: 1
  end_line: 248
  loc: 248
  verified_at: 2026-10-25T11:55:34Z
- path: `.github/scripts/run_runtime_tests.py`
  start_line: 1
  end_line: 54
  loc: 54
  verified_at: 2026-09-26T22:11:36Z
- path: `.github/workflows/test-runtime.yml`
  start_line: 1
  end_line: 175
  loc: 175
  verified_at: 2026-10-24T19:37:10Z
- path: `tests/unit/github_workflows/conftest.py`
  start_line: 1
  end_line: 85
  loc: 85
  verified_at: 2026-10-25T03:14:26Z
- path: `tests/experiments/cprofile_testing/profile_harness.py`
  start_line: 1
  end_line: 176
  loc: 176
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/spellbook/bind/test_stable_spell_fingerprint.py`
  start_line: 1
  end_line: 220
  loc: 220
  verified_at: 2026-10-18T23:13:06Z
  note: Rewritten for S1 and S2 (0.2.8257-0.2.8258).
- path: `tests/unit/melder/spellbook/bind/test_spell_code_digest.py`
  start_line: 1
  end_line: 464
  loc: 464
  verified_at: 2026-10-18T23:13:06Z
  note: what moves a spell_id and what does not (0.2.8257).
- path: `tests/unit/melder/spellbook/bind/test_spell_code_digest_libraries.py`
  start_line: 1
  end_line: 119
  loc: 119
  verified_at: 2026-10-18T23:13:06Z
  note: installed third-party code named by distribution version (0.2.8257).
- path: `tests/unit/melder/spellbook/bind/test_binding_manifest.py`
  start_line: 1
  end_line: 155
  loc: 155
  verified_at: 2026-12-06T11:17:47Z
  note: the binding manifest and its hash (0.2.8258); a retention setting hashed only when set (0.2.8322, #351).
- path: `tests/unit/melder/spellbook/bind/test_internal_registration_identity.py`
  start_line: 1
  end_line: 141
  loc: 141
  verified_at: 2026-10-10T11:47:06Z
  note: the registration guard's string identity - no MRO walk, instances by type, forked and claimed identities.
- path: `tests/unit/melder/spellbook/test_spellbook_creation_system_dependency_flags.py`
  start_line: 1
  end_line: 283
  loc: 283
  verified_at: 2026-09-30T20:10:45Z
- path: `tests/unit/melder/spellbook/test_spellbook_creation_system_parked_versions.py`
  start_line: 1
  end_line: 366
  loc: 366
  verified_at: 2026-10-16T11:13:43Z
  note: conjure's owner stamp of the versions parked before it (0.2.8248).
- path: `tests/unit/melder/aether/conduit/test_conduit_notch_target.py`
  start_line: 1
  end_line: 353
  loc: 353
  verified_at: 2026-12-15T23:02:21Z
  note: the notch target named by spell_id or Spell, resolved and checked before and inside the transaction
    (0.2.8249). Since 0.2.8334 (C15 of #209; it read 263) the stub Book's `_notch_spell` returns no check error,
    a check error it returns is raised after the transaction ended committed, `validate` is passed on and a
    non-bool `validate` is refused with nothing started (19 tests). Since 0.2.8335 (#372; it read 318) the Book
    is handed the NOTCH request id as `change_id` and the metadata carries `change_reason` (21 tests).
- path: `tests/unit/melder/aether/conduit/test_conduit_index_move_target.py`
  start_line: 1
  end_line: 232
  loc: 232
  verified_at: 2026-10-16T15:48:52Z
  note: the index moves name their spell by spell_id or Spell; the argument checks and the resolution (0.2.8249).
- path: `tests/unit/melder/spellbook/spell_compiler/phases/test_compiler_pool_snapshot_reads.py`
  start_line: 1
  end_line: 241
  loc: 241
  verified_at: 2026-12-22T19:07:23Z
- path: `tests/unit/melder/test_package_public_surface.py`
  start_line: 1
  end_line: 386
  loc: 386
  verified_at: 2026-10-15T22:33:31Z
- path: `tests/unit/melder/test_package_version_metadata.py`
  start_line: 1
  end_line: 113
  loc: 113
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/test_package_author_metadata.py`
  start_line: 1
  end_line: 18
  loc: 18
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/test_package_description_metadata.py`
  start_line: 1
  end_line: 19
  loc: 19
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/test_package_license_metadata.py`
  start_line: 1
  end_line: 16
  loc: 16
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/test_melder_registration_guard.py`
  start_line: 1
  end_line: 69
  loc: 69
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/test_system_documents.py`
  start_line: 1
  end_line: 263
  loc: 263
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/test_system_document_view.py`
  start_line: 1
  end_line: 1049
  loc: 1049
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/build_assets/test_build_asset_runner.py`
  start_line: 1
  end_line: 716
  loc: 716
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/build_assets/test_system_documents_builder.py`
  start_line: 1
  end_line: 994
  loc: 994
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/build_assets/test_agent_metadata_builder.py`
  start_line: 1
  end_line: 436
  loc: 436
  verified_at: 2026-12-06T11:17:47Z
  note: the agent-metadata builder; its `Package` pin asserts since 0.2.8321 (#353) that no harvested key names the
    removed module.
- path: `tests/unit/melder/utilities/synchronization/test_creation_gate.py`
  start_line: 1
  end_line: 579
  loc: 579
  verified_at: 2026-12-12T12:36:52Z
- path: `tests/unit/melder/utilities/synchronization/test_creation_gate_controller.py`
  start_line: 1
  end_line: 749
  loc: 749
  verified_at: 2026-12-12T12:36:52Z
- path: `tests/unit/melder/utilities/synchronization/test_load_gate.py`
  start_line: 1
  end_line: 711
  loc: 711
  verified_at: 2026-12-19T22:08:40Z
  note: the LoadGate's units (27 tests; three for `admits_calling_thread` since 0.2.8340, C17 of #209).
- path: `tests/unit/melder/utilities/synchronization/test_phase_scheduler.py`
  start_line: 1
  end_line: 629
  loc: 629
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/utilities/custom_exceptions/test_spellbook_validation_error.py`
  start_line: 1
  end_line: 404
  loc: 404
  verified_at: 2026-10-16T17:07:35Z
  note: the conjure validation report; a gating warning shown as a spell's reason (0.2.8250).
- path: `tests/unit/melder/utilities/helpers/test_signature_reflection.py`
  start_line: 1
  end_line: 221
  loc: 221
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/utilities/test_caching_system.py`
  start_line: 1
  end_line: 742
  loc: 742
  verified_at: 2026-10-15T22:33:31Z
- path: `tests/unit/melder/utilities/ai_native_support_tools/test_agent_text_reader.py`
  start_line: 1
  end_line: 581
  loc: 581
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/melder/utilities/data_structures/test_abstract_elastic_pool_multithreaded.py`
  start_line: 1
  end_line: 265
  loc: 265
  verified_at: 2026-10-12T20:34:01Z
- path: `tests/unit/melder/utilities/general_base/test_cleanable_cleanup_contexts.py`
  start_line: 1
  end_line: 114
  loc: 114
  verified_at: 2026-09-27T23:41:28Z
- path: `tests/unit/github_workflows/test_ci_policy.py`
  start_line: 1
  end_line: 604
  loc: 604
  verified_at: 2026-10-25T00:34:42Z
- path: `tests/unit/github_workflows/test_workflow_contracts.py`
  start_line: 1
  end_line: 1114
  loc: 1114
  verified_at: 2026-10-25T03:14:26Z
- path: `tests/unit/github_workflows/test_candidate_publication.py`
  start_line: 1
  end_line: 565
  loc: 565
  verified_at: 2026-10-25T00:34:42Z
- path: `tests/unit/github_workflows/test_candidate_provenance.py`
  start_line: 1
  end_line: 1169
  loc: 1169
  verified_at: 2026-10-25T00:34:42Z
  note: the candidate provenance check's five layers on a recorded attestation and on certificates built byte by byte.
- path: `tests/unit/github_workflows/test_release_provenance.py`
  start_line: 1
  end_line: 667
  loc: 667
  verified_at: 2026-10-25T03:14:26Z
  note: the release provenance check: run identity, exact signer, PyPI fetch, a real release certificate, end to end.
- path: `tests/unit/github_workflows/test_source_qualification.py`
  start_line: 1
  end_line: 412
  loc: 412
  verified_at: 2026-10-06T11:24:15Z
- path: `tests/unit/github_workflows/test_python_runtime_matrix.py`
  start_line: 1
  end_line: 539
  loc: 539
  verified_at: 2026-10-24T21:52:32Z
- path: `tests/unit/github_workflows/test_distributions.py`
  start_line: 1
  end_line: 185
  loc: 185
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/github_workflows/test_checkout_identity.py`
  start_line: 1
  end_line: 130
  loc: 130
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/github_workflows/test_sdist_normalization.py`
  start_line: 1
  end_line: 86
  loc: 86
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/llm_support/test_builder.py`
  start_line: 1
  end_line: 376
  loc: 376
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/unit/architecture_and_design/test_architecture_docs_tool.py`
  start_line: 1
  end_line: 278
  loc: 278
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/spellbook/test_conjure_cache_restage.py`
  start_line: 1
  end_line: 212
  loc: 212
  verified_at: 2026-10-15T22:33:31Z
- path: `tests/component/melder/spellbook/test_spell_id_process_stability.py`
  start_line: 1
  end_line: 109
  loc: 109
  verified_at: 2026-10-18T23:13:06Z
  note: Rewritten for S1 and S2 (0.2.8257-0.2.8258).
- path: `tests/component/melder/spellbook/test_spellbook_component_spell_identity.py`
  start_line: 1
  end_line: 187
  loc: 187
  verified_at: 2026-10-18T23:13:06Z
  note: one object, one spell, over real wiring (0.2.8257-0.2.8258).
- path: `tests/component/melder/spellbook/test_spellbook_component_dispose_spell_releases_contracts_first.py`
  start_line: 1
  end_line: 120
  loc: 120
  verified_at: 2026-10-25T11:55:34Z
  note: `_dispose_spell` runs `release_contracts` between its decision and its disposal, never for a
    refusal; a raising hook disposes nothing and a retry completes (0.2.8261).
    Rewritten for one binding per index (0.2.8273).
- path: `tests/component/melder/spellbook/test_spellbook_component_staged_version_keeps_active_signature.py`
  start_line: 1
  end_line: 394
  loc: 394
  verified_at: 2026-11-30T16:37:25Z
  note: staging, an index move back and a lone parked disposal keep the active spell's binding signature
    (0.2.8263). Rewritten for one binding per index (0.2.8273): a staging under another key is refused.
- path: `tests/component/melder/spellbook/test_conjure_refusal_leaves_frame_unsettled_component.py`
  start_line: 1
  end_line: 148
  loc: 148
  verified_at: 2026-09-30T00:31:41Z
- path: `tests/component/melder/spellbook/test_scan_bind_parity_component.py`
  start_line: 1
  end_line: 201
  loc: 201
  verified_at: 2026-10-10T09:33:01Z
  note: scanned registrations over real Book wiring and the failed-scan boundary in five modes (0.2.8228).
- path: `tests/component/melder/utilities/synchronization/test_creation_gate_component.py`
  start_line: 1
  end_line: 303
  loc: 303
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/utilities/synchronization/test_load_gate_scheduler_cohort_component.py`
  start_line: 1
  end_line: 368
  loc: 368
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/utilities/synchronization/test_phase_scheduler_pipeline_component.py`
  start_line: 1
  end_line: 180
  loc: 180
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/component/melder/utilities/test_agent_text_reader_component.py`
  start_line: 1
  end_line: 290
  loc: 290
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/conduit/test_conduit_integration_concurrency.py`
  start_line: 1
  end_line: 1738
  loc: 1738
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/conduit/test_conduit_integration_lifecycle.py`
  start_line: 1
  end_line: 669
  loc: 669
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/conduit/test_conduit_integration_links_contracts.py`
  start_line: 1
  end_line: 758
  loc: 758
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/conduit/test_conduit_integration_existence.py`
  start_line: 1
  end_line: 406
  loc: 406
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/conduit/test_conduit_integration_scope_resolution_alignment.py`
  start_line: 1
  end_line: 718
  loc: 718
  verified_at: 2026-10-15T22:33:31Z
- path: `tests/integration/melder/conduit/test_conduit_integration_spellspace_scope_safety.py`
  start_line: 1
  end_line: 330
  loc: 330
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/conduit/test_conduit_integration_disposal_ordering.py`
  start_line: 1
  end_line: 342
  loc: 342
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/conduit/test_conduit_integration_disposal_failures.py`
  start_line: 1
  end_line: 142
  loc: 142
  verified_at: 2026-09-27T23:41:28Z
- path: `tests/integration/melder/conduit/test_conduit_integration_transfer_ownership.py`
  start_line: 1
  end_line: 288
  loc: 288
  verified_at: 2026-10-14T23:59:35Z
- path: `tests/integration/melder/conduit/test_ordered_disposal_runtime.py`
  start_line: 1
  end_line: 133
  loc: 133
  verified_at: 2026-10-25T13:29:00Z
- path: `tests/integration/melder/multithreading/test_multithreading_link_bind_contract_features.py`
  start_line: 1
  end_line: 1069
  loc: 1069
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/multithreading/test_contract_mutation_during_meld_resolution_integration.py`
  start_line: 1
  end_line: 353
  loc: 353
  verified_at: 2026-10-16T17:07:35Z
  note: a contract mutation forced inside a meld's resolution pass (0.2.8227); the consumer is
    marked before the forced meld (0.2.8250).
- path: `tests/integration/melder/multithreading/test_multithreading_spell_system_states.py`
  start_line: 1
  end_line: 959
  loc: 959
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/multithreading/test_multithreading_meld_lock_order_deadlock.py`
  start_line: 1
  end_line: 540
  loc: 540
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/multithreading/test_multithreading_system_document_view.py`
  start_line: 1
  end_line: 415
  loc: 415
  verified_at: 2026-09-28T09:42:05Z
  note: deterministic partial-publication/retry regressions plus concurrent lazy-load and query contracts.
- path: `tests/integration/melder/multithreading/test_multithreading_agent_text_reader.py`
  start_line: 1
  end_line: 359
  loc: 359
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/live_sim/test_live_sim_automatic.py`
  start_line: 1
  end_line: 48
  loc: 48
  verified_at: 2026-09-26T22:11:36Z
- path: `tests/integration/melder/live_sim/test_live_sim_dynamic.py`
  start_line: 1
  end_line: 82
  loc: 82
  verified_at: 2026-09-26T22:11:36Z

- path: `tests/unit/melder/spellbook/spell_compiler/shared_assets/test_site_plan_door_held_root.py`
  start_line: 1
  end_line: 407
  loc: 407
  verified_at: 2026-10-25T13:29:00Z
- path: `tests/integration/melder/conduit/test_conduit_integration_door_held_first_build.py`
  start_line: 1
  end_line: 324
  loc: 324
  verified_at: 2026-09-26T22:15:16Z
- path: `tests/integration/melder/conduit/test_conduit_integration_many_child_belongs_to_the_scope_that_built_it.py`
  start_line: 1
  end_line: 211
  loc: 211
  verified_at: 2026-10-25T13:29:00Z
- path: `tests/integration/melder/conduit/test_conduit_integration_cluster_member_lifetime.py`
  start_line: 1
  end_line: 352
  loc: 352
  verified_at: 2026-10-14T23:59:35Z
- path: `tests/integration/melder/conduit/test_conduit_integration_holder_cleanup_leaves_its_many_children.py`
  start_line: 1
  end_line: 446
  loc: 446
  verified_at: 2026-10-25T13:29:00Z
- path: `tests/integration/melder/spellbook/test_spellbook_integration_validation_system.py`
  start_line: 1
  end_line: 1805
  loc: 1805
  verified_at: 2026-12-22T19:07:23Z
  note: remeasured 2026-11-08 (it read 1797) after the 0.2.8278 class-lookup lane edited it.
- path: `tests/unit/melder/spellbook/spell_crafter/validation/strategies/test_duplicate_spell_name_strategy.py`
  start_line: 1
  end_line: 553
  loc: 553
  verified_at: 2026-09-30T18:35:14Z

- path: `tests/unit/melder/aether/conduit/creations/test_managed_spell_quantity.py`
  start_line: 1
  end_line: 1076
  loc: 1076
  verified_at: 2026-12-06T11:17:47Z
  note: the managed pool per mode: reserve, waits, put_back and resets, destroy, adopt, abandon, cleanup (0.2.8243);
    the rebind under the same spell_id (0.2.8254).
    The deadline-across-wakeups regression controls clock/wait boundaries and checks remaining budgets (2026-10-19).
- path: `tests/unit/melder/aether/conduit/creations/test_managed_spell_quantity_multithreaded.py`
  start_line: 1
  end_line: 317
  loc: 317
  verified_at: 2026-12-06T11:17:47Z
  note: eight barrier-released threads against the pool's limits, waits and teardown (0.2.8243); a rebinding
    ninth thread (0.2.8254).
- path: `tests/unit/melder/aether/conduit/creations/test_creations_managed_quantities.py`
  start_line: 1
  end_line: 439
  loc: 439
  verified_at: 2026-12-06T11:17:47Z
  note: the Creations pool map: ensure, cleanup order, the managed row, the registry calls (0.2.8243-0.2.8244); the
    rebind after the store lock (0.2.8254).
- path: `tests/unit/melder/aether/conduit/creations/test_creations_discard_managed_quantity.py`
  start_line: 1
  end_line: 152
  loc: 152
  verified_at: 2026-10-15T22:33:31Z
  note: the identity-checked discard of a pool a transfer stamp composed (0.2.8246).
- path: `tests/unit/melder/aether/conduit/creations/test_release_managed_spell.py`
  start_line: 1
  end_line: 550
  loc: 550
  verified_at: 2026-12-06T11:17:47Z
  note: the Aether-owned release registry: singleton, routing, filters, ambiguity, lease, describe (0.2.8244).
- path: `tests/unit/melder/aether/conduit/creations/test_release_managed_spell_multithreaded.py`
  start_line: 1
  end_line: 244
  loc: 244
  verified_at: 2026-12-06T11:17:47Z
  note: releases and registrations against the registry's copy-on-write maps under eight threads (0.2.8244).
- path: `tests/unit/melder/aether/conduit/creations/test_managed_spell_lease.py`
  start_line: 1
  end_line: 203
  loc: 203
  verified_at: 2026-12-06T11:17:47Z
  note: the lease: one release, `with` releasing on exit and on raise, never suppressing (0.2.8244).
- path: `tests/unit/melder/aether/conduit/meld/test_meld_doors_managed_spell_quantity.py`
  start_line: 1
  end_line: 180
  loc: 180
  verified_at: 2026-12-06T11:17:47Z
  note: the meld doors' purge, existing-object and live-probe answers for a managed spell (0.2.8243).
- path: `tests/unit/melder/aether/conduit/conduit_ward/transfer/test_transfer_of_ownership_owner_stamps.py`
  start_line: 1
  end_line: 484
  loc: 484
  verified_at: 2026-10-16T11:13:43Z
  note: the owner stamp through a transfer's flip, migration and rollback (0.2.8246).
- path: `tests/unit/melder/aether/test_static_rooms_managed_spell_quantity.py`
  start_line: 1
  end_line: 100
  loc: 100
  verified_at: 2026-10-15T22:33:31Z
  note: static rooms treat a managed spell like `many` (0.2.8243).
- path: `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_non_resolvable.py`
  start_line: 1
  end_line: 498
  loc: 498
  verified_at: 2026-12-16T17:59:22Z
  note: the capability flag, `register_index`'s write and re-publication, the published set (0.2.8247). Since
    0.2.8335 (#372; it read 484) a failing callback propagates from the re-publication.
- path: `tests/unit/melder/aether/dev_ops/risk_manager/test_risk_manager_non_resolvable.py`
  start_line: 1
  end_line: 298
  loc: 298
  verified_at: 2026-12-15T23:02:21Z
  note: RiskManager's Book flag ignores flagged lineages, on a real registry (0.2.8247).
- path: `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_dependent_walk.py`
  start_line: 1
  end_line: 389
  loc: 389
  verified_at: 2026-12-16T17:59:22Z
  note: the registry's downstream walk, a binding key per lineage, the contract mark walking
    on (0.2.8250). Since 0.2.8337 (C4 of #209; it read 388) its tests read the marks on the lineage states.
- path: `tests/unit/melder/crystallizer/test_spell_crystal_managed_options.py`
  start_line: 1
  end_line: 230
  loc: 230
  verified_at: 2026-12-06T11:17:47Z
  note: the crystal's managed options and RecordVersion 4.2.0 (0.2.8242). Rewritten for S1 and S2 (0.2.8257-0.2.8258).
    Rewritten for one binding per index (0.2.8273): 5.0.0 refuses the 4.x records. Record 5.1.0: the elastic
    retention settings recorded only when set and replayed (0.2.8322, #351).
- path: `tests/unit/melder/crystallizer/test_spell_crystal_binding_hash.py`
  start_line: 1
  end_line: 79
  loc: 79
  verified_at: 2026-10-18T23:13:06Z
  note: the crystal's binding hash, record 4.3.0 (0.2.8258).
- path: `tests/unit/melder/spellbook/bind/test_bind_managed_spell_options.py`
  start_line: 1
  end_line: 511
  loc: 511
  verified_at: 2026-10-18T23:13:06Z
  note: the four managed bind options at the Bind seam: defaults, refusals, settings outside the id (0.2.8242,
    0.2.8254). Rewritten for S1 and S2 (0.2.8257-0.2.8258).
- path: `tests/unit/melder/spellbook/bind/test_spell_index_selected_probe.py`
  start_line: 1
  end_line: 64
  loc: 64
  verified_at: 2026-10-15T22:33:31Z
  note: SpellIndex's cleanup-safe selected-version probe (0.2.8244).
- path: `tests/unit/melder/spellbook/spell_compiler/shared_assets/test_site_plan_lowering_managed.py`
  start_line: 1
  end_line: 888
  loc: 888
  verified_at: 2026-12-06T11:17:47Z
  note: the plans' managed site: lease, miss, returns, recorded children, overrides (0.2.8245); the missing-pool
    text (0.2.8248).
- path: `tests/unit/melder/spellbook/spell_compiler/test_managed_dispense_seams.py`
  start_line: 1
  end_line: 101
  loc: 101
  verified_at: 2026-10-15T22:33:31Z
  note: the phase 9-11 seams a managed spell passes (0.2.8245).
- path: `tests/unit/melder/spellbook/test_existence_managed_spell_quantity.py`
  start_line: 1
  end_line: 52
  loc: 52
  verified_at: 2026-11-02T12:02:57Z
  note: the seventh Existence member (0.2.8241).
- path: `tests/unit/melder/spellbook/test_scan_bind_managed_options.py`
  start_line: 1
  end_line: 205
  loc: 205
  verified_at: 2026-10-15T22:33:31Z
  note: scan_bind declaring and replaying the managed options (0.2.8242).
- path: `tests/unit/melder/spellbook/test_spell_managed_quantity_stamp.py`
  start_line: 1
  end_line: 185
  loc: 185
  verified_at: 2026-10-18T23:13:06Z
  note: an owner stamp ensuring the managed version's pool (0.2.8243). Remeasured (it had drifted).
- path: `tests/unit/melder/spellbook/test_spell_managed_spell_options.py`
  start_line: 1
  end_line: 121
  loc: 121
  verified_at: 2026-10-15T22:33:31Z
  note: the Spell's read-only managed options (0.2.8242).
- path: `tests/unit/melder/spellbook/test_spellbinder_managed_options.py`
  start_line: 1
  end_line: 106
  loc: 106
  verified_at: 2026-10-15T22:33:31Z
  note: SpellBinder staging a managed binding (0.2.8242).
- path: `tests/unit/melder/utilities/custom_exceptions/test_managed_spell_exhausted_error.py`
  start_line: 1
  end_line: 52
  loc: 52
  verified_at: 2026-10-15T22:33:31Z
  note: the exhaustion error's texts and type (0.2.8243).
- path: `tests/unit/melder/utilities/custom_exceptions/test_spell_id_collision_error.py`
  start_line: 1
  end_line: 71
  loc: 71
  verified_at: 2026-12-06T12:58:10Z
  note: the guard's typed error, its spell_id, its unchanged text and the root export (GitHub #356).
- path: `tests/unit/melder/utilities/custom_exceptions/test_spellbook_validation_error_preface.py`
  start_line: 1
  end_line: 97
  loc: 97
  verified_at: 2026-10-19T13:16:16Z
  note: SpellbookValidationError's one-line preface and its refusals (0.2.8262).
- path: `tests/component/melder/aether/conduit/test_conduit_component_managed_spell_quantity.py`
  start_line: 1
  end_line: 491
  loc: 491
  verified_at: 2026-10-15T22:33:31Z
  note: leases through real melds, injections and `managed_spell_meld` (0.2.8245).
- path: `tests/component/melder/aether/conduit/test_conduit_component_probe_and_purge_reach_every_version.py`
  start_line: 1
  end_line: 788
  loc: 788
  verified_at: 2026-10-25T03:47:32Z
  note: purge and the live-creation probes by spell_id: parked, split, borrowed and transferred versions, and the
    refusals that stay (0.2.8269).
- path: `tests/component/melder/aether/conduit/test_conduit_component_rebind_while_old_objects_are_alive.py`
  start_line: 1
  end_line: 326
  loc: 326
  verified_at: 2026-10-25T13:29:00Z
  note: a rebind while the removed definition's objects are alive: another binding's own disposal methods and a
    held slotted spell rebound as `many` melding a new object, with their controls (2026-10-25); strict xfails
    until 0.2.8274.
- path: `tests/component/melder/aether/dev_ops/spell_system_states/test_non_resolvable_validation_flag_component.py`
  start_line: 1
  end_line: 456
  loc: 456
  verified_at: 2026-10-16T01:19:21Z
  note: non-resolvable definitions keep the Book flag down through worlds, notches, transfers and races (0.2.8247).
- path: `tests/integration/melder/conduit/test_conduit_integration_managed_quantity_pool.py`
  start_line: 1
  end_line: 263
  loc: 263
  verified_at: 2026-10-18T23:13:06Z
  note: pools in the owning root's store through conjure, binds, teardown and the probes (0.2.8243).
    Rewritten for S1 and S2 (0.2.8257-0.2.8258).
- path: `tests/integration/melder/conduit/test_conduit_integration_managed_spell_quantity.py`
  start_line: 1
  end_line: 309
  loc: 309
  verified_at: 2026-10-25T11:55:34Z
  note: leases through real worlds: frames, binding names, notches, borrowers, lessers, a restore (0.2.8245).
    Rewritten for S1 and S2 (0.2.8257-0.2.8258). Rewritten for one binding per index (0.2.8273).
- path: `tests/integration/melder/conduit/test_conduit_integration_release_managed_spell.py`
  start_line: 1
  end_line: 336
  loc: 336
  verified_at: 2026-10-18T23:13:06Z
  note: the registry routing releases to the pools of live roots (0.2.8244).
    Rewritten for S1 and S2 (0.2.8257-0.2.8258).
- path: `tests/integration/melder/conduit/test_conduit_integration_managed_transfer.py`
  start_line: 1
  end_line: 361
  loc: 361
  verified_at: 2026-10-25T13:29:00Z
  note: pools and owner stamps through moves, no-moves and failed transfers (0.2.8246).
    Rewritten for S1 and S2 (0.2.8257-0.2.8258).
- path: `tests/integration/melder/conduit/test_conduit_integration_managed_settings_rebind.py`
  start_line: 1
  end_line: 184
  loc: 184
  verified_at: 2026-10-18T01:46:13Z
  note: settings outside the spell_id: a settings-only re-stage refused; a rebind keeps one spell and pool
    (0.2.8254).
- path: `tests/integration/melder/conduit/test_conduit_integration_notch_revalidation.py`
  start_line: 1
  end_line: 904
  loc: 904
  verified_at: 2026-12-17T13:28:08Z
  note: contract consumers and dependents following notches, grants and uncontracts; the
    meld-vs-notch race as a non-strict xfail (0.2.8250). Rewritten for S1 and S2 (0.2.8257-0.2.8258).
    Rewritten for one binding per index (0.2.8273). Remeasured 2026-11-08 (it read 778): the race test carries
    no xfail since 0.2.8275, and C4 is a HIDDEN_PROVIDER refusal of a class annotation - 0.2.8278 made it an
    unresolved input, the 0.2.8281 patch a refusal (corrected 2026-11-08; this note read "the 0.2.8278 lane
    rewrote C4 as a HIDDEN_PROVIDER refusal ... which the Conduit Integration Cluster entry does not describe
    yet"); the cluster entry describes it since the follow-up pass of 2026-11-08.
- path: `tests/integration/melder/conduit/test_conduit_integration_probe_and_purge_during_notches.py`
  start_line: 1
  end_line: 189
  loc: 189
  verified_at: 2026-10-25T03:47:32Z
  note: probes and purges by spell_id racing notches, from the lender and an index-link borrower (0.2.8269).
- path: `tests/integration/melder/crystallizer/test_managed_spell_options_record_integration.py`
  start_line: 1
  end_line: 302
  loc: 302
  verified_at: 2026-12-06T11:17:47Z
  note: managed options through record, restore and graft (0.2.8242). Rewritten for S1 and S2 (0.2.8257-0.2.8258).
    Rewritten for one binding per index (0.2.8273). An elastic spell's retention settings through record, restore
    and graft (0.2.8322, #351).
- path: `tests/integration/melder/crystallizer/test_ordered_disposal_replay.py`
  start_line: 1
  end_line: 359
  loc: 359
  verified_at: 2026-10-25T11:55:34Z
  note: disposal order through a record; a receiving policy keeps every spell_id (0.2.8258).
    Rewritten for S1 and S2 (0.2.8257-0.2.8258). Rewritten for one binding per index (0.2.8273).
- path: `tests/integration/melder/spellbook/test_managed_bind_options_integration.py`
  start_line: 1
  end_line: 180
  loc: 180
  verified_at: 2026-10-18T23:13:06Z
  note: managed bind options through a real Spellbook and its root (0.2.8242); settings outside the id (0.2.8254).
    Rewritten for S1 and S2 (0.2.8257-0.2.8258).
- path: `tests/integration/melder/spellbook/test_spellbook_integration_parked_before_conjure.py`
  start_line: 1
  end_line: 256
  loc: 256
  verified_at: 2026-10-25T13:29:00Z
  note: versions staged before or after conjure meld after a notch, every family (0.2.8248).
    Rewritten for one binding per index (0.2.8273).
- path: `tests/integration/melder/spellbook/test_direct_cleanup_refuses_active_member_with_parked_versions_integration.py`
  start_line: 1
  end_line: 320
  loc: 320
  verified_at: 2026-11-30T16:37:25Z
  note: the three cleanup doors refuse an index's active version while parked versions remain; the
    remedies; a sole member still removed (0.2.8256). Since 0.2.8318 a direct cleanup refuses with
    `cleanup_spell`'s text and the Book's door is the private `_cleanup_and_remove_spell`.
- path: `tests/integration/melder/spellbook/test_separated_version_is_known_to_its_frame_integration.py`
  start_line: 1
  end_line: 435
  loc: 435
  verified_at: 2026-10-25T11:55:34Z
  note: a version moved into an index of its own is found by spell_id, granted, transferred and guarded
    against a second bind; the root's teardown takes its index; residency reads it parked (0.2.8259).
    Rewritten for one binding per index (0.2.8273): French goes active once English is disposed.
- path: `tests/integration/melder/spellbook/test_book_teardown_retires_parked_versions_integration.py`
  start_line: 1
  end_line: 333
  loc: 333
  verified_at: 2026-10-25T11:55:34Z
  note: a Book's teardown retires its parked versions and the indexes only they hold, and a version's own
    `cleanup()` returns afterwards; active-only and disposed-first controls (0.2.8260).
    Rewritten for one binding per index (0.2.8273).
- path: `tests/integration/melder/aether/conduit/test_cleanup_releases_contracts_integration.py`
  start_line: 1
  end_line: 310
  loc: 310
  verified_at: 2026-10-25T11:55:34Z
  note: a lender's cleanup_spell takes the version out of every contract first - index-link members and
    version grants, from every door - and a refused cleanup changes none (0.2.8261).
    Rewritten for one binding per index (0.2.8273).
- path: `tests/integration/melder/aether/conduit/test_notch_refused_at_commit_integration.py`
  start_line: 1
  end_line: 725
  loc: 725
  verified_at: 2026-12-14T21:39:03Z
  note: from 0.2.8262 to 0.2.8333, a notch whose incoming version fails its structural check refused with nothing
    moved - lender, borrower, address claims, Nexus and the research journal (0.2.8262).
    Rewritten for one binding per index (0.2.8273): a staging at another address is refused.
    Remeasured 2026-11-08 (it read 614) after the 0.2.8278 class-lookup lane edited it.
    Rewritten at 0.2.8334 (C15 of #209; it read 626), name kept: such a notch stands, the version active and
    broken for lender and borrower, the call raising after the commit and naming the version to notch back to; a
    notch back restores it; the Nexus record and the journal follow the notch; every notch checks its version
    fresh, and `validate=False` checks none (18 tests).
- path: `tests/integration/melder/aether/conduit/test_notch_spell_by_id_integration.py`
  start_line: 1
  end_line: 287
  loc: 287
  verified_at: 2026-10-25T11:55:34Z
  note: the stage -> notch -> meld loop by spell_id, its revert, and foreign targets refused intact (0.2.8249).
    Rewritten for S1 and S2 (0.2.8257-0.2.8258). Rewritten for one binding per index (0.2.8273).
- path: `tests/integration/melder/aether/conduit/test_index_moves_by_spell_id_integration.py`
  start_line: 1
  end_line: 265
  loc: 265
  verified_at: 2026-10-25T11:55:34Z
  note: add and remove by spell_id in a dynamic world; the refusals leave both indexes intact (0.2.8249).
    Rewritten for S1 and S2 (0.2.8257-0.2.8258).
    Rewritten for one binding per index (0.2.8273): a move onto an index bound another way is refused.
- path: `tests/integration/melder/aether/conduit/test_spell_index_meld_and_contract_lifecycle.py`
  start_line: 1
  end_line: 271
  loc: 271
  verified_at: 2026-10-16T21:54:02Z
  note: meld and contract lifecycle on real dynamic conduits; one version, one copy - the unlink after a notch in
    either member order and the removal of a parked version's grant (0.2.8251).
- path: `tests/unit/melder/aether/test_command_system_spell_id_lookups.py`
  start_line: 1
  end_line: 287
  loc: 287
  verified_at: 2026-10-17T23:33:39Z
  note: the Rift rooms' lookups by spell_id and source id answer the version named, the static room melds only it,
    and the command is renamed with no alias (0.2.8253).
- path: `tests/component/melder/spellbook/test_spellbook_component_find_spell_by_spell_id.py`
  start_line: 1
  end_line: 319
  loc: 319
  verified_at: 2026-10-25T11:55:34Z
  note: `find_spell_by_spell_id` answers each spell_id with its own Spell through notch, index moves, transfer and
    disposal, by single-key reads (0.2.8253). Rewritten for one binding per index (0.2.8273).
- path: `tests/integration/melder/aether/conduit/test_spell_id_lookup_returns_that_spell_integration.py`
  start_line: 1
  end_line: 235
  loc: 235
  verified_at: 2026-10-17T23:33:39Z
  note: a spell_id answers that spell on a lender and its borrower: permissions, grants by a parked spell_id, and the
    transfer and dependency guards (0.2.8253).
- path: `tests/integration/melder/aether/rift/test_rift_spell_id_lookups_return_that_spell_integration.py`
  start_line: 1
  end_line: 156
  loc: 156
  verified_at: 2026-10-25T11:55:34Z
  note: a capability room answers the active version by spell_id, source id and index and refuses a parked one
    (0.2.8253). Rewritten for one binding per index (0.2.8273).
- path: `tests/component/melder/spellbook/test_spellbook_component_index_keeps_its_first_binding.py`
  start_line: 1
  end_line: 547
  loc: 547
  verified_at: 2026-10-25T11:55:34Z
  note: a SpellIndex keeps its first version's binding: staging and index moves refuse another binding with
    nothing registered or moved; a notch keeps the address and never takes one another spell holds (0.2.8273).
- path: `tests/unit/melder/spellbook/bind/test_spell_index_binding_signature.py`
  start_line: 1
  end_line: 145
  loc: 145
  verified_at: 2026-10-25T11:55:34Z
  note: `signature_of`, `for_binding` and `check_admits`: the kind and the address an index admits (0.2.8273).
- path: `tests/unit/melder/aether/test_lookup_container_repoint.py`
  start_line: 1
  end_line: 82
  loc: 82
  verified_at: 2026-10-25T11:55:34Z
  note: `LookupContainer.repoint`, the address claim's compare-and-set a notch uses (0.2.8273).
- path: `tests/integration/melder/crystallizer/test_graft_merge_keeps_the_target_binding_integration.py`
  start_line: 1
  end_line: 313
  loc: 313
  verified_at: 2026-10-25T11:55:34Z
  note: a graft's merge parks only the members bound as its target is; the others are shortfalls with nothing
    registered (0.2.8273).
- path: `tests/unit/melder/crystallizer/persistence/test_record_version_and_json_contract.py`
  start_line: 1
  end_line: 352
  loc: 352
  verified_at: 2026-12-06T11:17:47Z
  note: record versioning and the JSON contract: the stamp is 5.1.0, a newer major is refused with the upgrade
    instruction and every major below 5 with the reason and the remedy (0.2.8273). The stamp was 5.0.0 at 0.2.8273,
    the patch 5.0.1 from 0.2.8302 and the minor 5.1.0 from 0.2.8322 (corrected 2026-12-06: it read 5.0.0).
- path: `tests/component/melder/aether/conduit/test_conduit_component_store_slots_by_binding.py`
  start_line: 1
  end_line: 381
  loc: 381
  verified_at: 2026-10-25T13:29:00Z
  note: a store files each binding apart: S2's silent form and S3-S9 of the store probe, the same-binding slot,
    `meld_existing_spell` by binding and a transfer of every binding (0.2.8274).
- path: `tests/unit/melder/aether/conduit/creations/test_creations_store_slots.py`
  start_line: 1
  end_line: 237
  loc: 237
  verified_at: 2026-10-25T13:29:00Z
  note: a store's shelves: every writer, the count, purge, extract and restore by key, concurrent first filings
    (0.2.8274).
- path: `tests/unit/melder/spellbook/test_spell_store_key.py`
  start_line: 1
  end_line: 87
  loc: 87
  verified_at: 2026-10-25T13:29:00Z
  note: `Spell.store_key`: the spell_id and the binding hash, one per binding, kept after cleanup (0.2.8274).
- path: `tests/unit/melder/spellbook/spell_compiler/shared_assets/test_store_key_emission.py`
  start_line: 1
  end_line: 187
  loc: 187
  verified_at: 2026-10-25T13:29:00Z
  note: plans, doors and solo executors file and read store slots by the store key (0.2.8274).
- path: `tests/unit/melder/utilities/test_caching_system_refused_save.py`
  start_line: 1
  end_line: 485
  loc: 485
  verified_at: 2026-11-08T12:43:38Z
  note: `CachingSystem.emit()` reports a refused save as False, leaves no temp file and keeps its payloads; the
    Windows rename retry and its budget, one WARNING per bundle, a temp file per writer (0.2.8266).
- path: `tests/component/melder/aether/conduit/test_conduit_component_refused_cache_save_does_not_fail_meld.py`
  start_line: 1
  end_line: 434
  loc: 434
  verified_at: 2026-11-08T12:43:38Z
  note: a refused cache save, at the rename or the temp write, fails no meld door: conduit melds, a conjure, a
    managed lease, a spellspace meld (0.2.8266).
- path: `tests/integration/melder/conduit/test_conduit_integration_windows_held_cache_bundle.py`
  start_line: 1
  end_line: 594
  loc: 594
  verified_at: 2026-11-08T12:43:38Z
  note: Windows only: the save against a rename Windows refuses while the bundle is held open - the premise, a
    hold within the retries, one that outlasts them, a meld through a refused save (2026-10-24).
- path: `tests/component/melder/spellbook/test_spellbook_component_notch_seam_checks_incoming_first.py`
  start_line: 1
  end_line: 255
  loc: 255
  verified_at: 2026-11-08T12:50:29Z
  note: the notch seam refuses a target disposed after the conduit's check, one `cleanup_spell` is disposing and
    one parked in another index, before anything moves; a control notch stands (0.2.8285).
- path: `tests/unit/melder/test_package_ships_no_scratch_modules.py`
  start_line: 1
  end_line: 34
  loc: 34
  verified_at: 2026-11-08T12:43:38Z
  note: no `.py` file with "scratch" in its name ships under the package (0.2.8284).
- path: `tests/unit/architecture_and_design/test_lifetime_pages_name_every_existence_member.py`
  start_line: 1
  end_line: 104
  loc: 104
  verified_at: 2026-11-08T12:43:38Z
  note: both lifetime design pages name every `Existence` member as a code span (GitHub #255).
- path: `tests/unit/architecture_and_design/test_source_follows_the_code_rules.py`
  start_line: 1
  end_line: 239
  loc: 239
  verified_at: 2026-12-06T12:34:17Z
  note: no `|` union annotation, `type: ignore` or `__future__` annotations import in src/melder (#357).
- path: `tests/unit/melder/spellbook/spell_crafter/validation/strategies/test_hidden_provider_strategy.py`
  start_line: 1
  end_line: 304
  loc: 304
  verified_at: 2026-11-08T14:40:42Z
  note: Phase 4 refuses a class lookup whose class is bound only under a frame or a name, naming each address
    and its SpellMap; a borrowed candidate named as an owned one (0.2.8281).
- path: `tests/unit/melder/spellbook/spell_crafter/validation/test_hidden_provider_report.py`
  start_line: 1
  end_line: 285
  loc: 285
  verified_at: 2026-11-08T14:40:42Z
  note: `HiddenProviderReport`, the one renderer of the hidden-provider texts: candidates, lookups, entries,
    remedies and the five whole texts (0.2.8281).
- path: `tests/unit/melder/spellbook/spell_crafter/system/validation/test_empty_collection_strategy.py`
  start_line: 1
  end_line: 130
  loc: 130
  verified_at: 2026-11-08T14:40:42Z
  note: an empty required `list[Class]` names where its class is bound, at the mode's severity; the old texts
    kept byte for byte when nothing is (0.2.8281).
- path: `tests/unit/melder/utilities/custom_exceptions/test_unresolved_input_error.py`
  start_line: 1
  end_line: 187
  loc: 187
  verified_at: 2026-11-16T20:46:17Z
  note: UnresolvedInputError names where a class bound only under a frame or a name is, found live in the pool;
    "nothing registered provides it" only when nothing does (0.2.8281); a SpellMap parameter is named by its
    SpellMap (0.2.8303).
- path: `tests/unit/melder/crystallizer/test_crystallizer_gates.py`
  start_line: 1
  end_line: 143
  loc: 143
  verified_at: 2026-11-08T14:40:42Z
  note: activation-gated custody verbs, the sink's type guard, named profile routing and `RecordedUnitState`'s
    three members, CLEANED among them (catalogued 2026-11-08).
- path: `tests/component/melder/aether/conduit/test_conduit_component_waiting_consumer_wakes_for_its_provider.py`
  start_line: 1
  end_line: 1003
  loc: 1003
  verified_at: 2026-12-15T23:02:21Z
  note: the S1 matrix: a waiting consumer and its late twin give one answer - a bare provider wakes both, a
    framed one refuses both with HIDDEN_PROVIDER - across binds, notches and grants (0.2.8281).
- path: `tests/component/melder/aether/aetheric_mediator/test_aetheric_mediator_component.py`
  start_line: 1
  end_line: 621
  loc: 621
  verified_at: 2026-11-08T14:40:42Z
  note: the mediator plane as a real slice: its static dependency and lock guards, scope isolation, outcomes,
    reporting, seeded families and cleanup (catalogued 2026-11-08).
- path: `tests/component/melder/aether/aetheric_mediator/test_aetheric_mediator_concurrency_component.py`
  start_line: 1
  end_line: 1027
  loc: 1027
  verified_at: 2026-11-08T14:40:42Z
  note: every family on threads, participant rows never torn nor mixed from two commits, planes independent and
    cleaned once (catalogued 2026-11-08; the mixed-commit test and two controls joined it that day).
- path: `tests/component/melder/aether/conduit/test_conduit_component_policy_reader.py`
  start_line: 1
  end_line: 187
  loc: 187
  verified_at: 2026-11-08T14:40:42Z
  note: `Conduit.policy` reports the ward, ungated where the write is gated, round-trips and refuses when cleaned
    (catalogued 2026-11-08).
- path: `tests/component/melder/aether/dev_ops/change_control_manager/test_transaction_surface_component.py`
  start_line: 1
  end_line: 1032
  loc: 1032
  verified_at: 2026-12-15T23:02:21Z
  note: the change-control mediator on a live frame: planning, staged updates and the registry's live-session
    mirror (catalogued 2026-11-08).
- path: `tests/integration/melder/aether/test_aether_integration_change_control_transactions.py`
  start_line: 1
  end_line: 1819
  loc: 1819
  verified_at: 2026-11-08T14:40:42Z
  note: change control through real Books and roots: embargoes, scope admission across threads, registry
    mirrors, clusters and the frame disable flags (catalogued 2026-11-08).
- path: `tests/integration/melder/crystallizer/test_graft_refuses_an_address_the_host_frame_serves_integration.py`
  start_line: 1
  end_line: 108
  loc: 108
  verified_at: 2026-11-08T14:40:42Z
  note: a graft whose recorded spell's address the host frame serves is refused at its anchor bind, once per
    address shape (0.2.8279).
- path: `tests/integration/melder/crystallizer/test_crystallizer_lifecycle_integration.py`
  start_line: 1
  end_line: 403
  loc: 403
  verified_at: 2026-11-08T14:40:42Z
  note: record lifecycle seams on the real runtime: staged custody, notch moves, recorded states with CLEANED,
    a reborn MutationResearch composition, frame eviction (catalogued 2026-11-08).
- path: `tests/integration/melder/aether/conduit/test_one_active_spell_per_address_integration.py`
  start_line: 1
  end_line: 884
  loc: 884
  verified_at: 2026-11-08T14:40:42Z
  note: two spells are never active at one address: every same-frame path refuses the second, and transfers
    and links across frames are refused (0.2.8279-0.2.8280).
- path: `tests/integration/melder/spellbook/test_class_lookup_hidden_by_a_frame_is_refused_integration.py`
  start_line: 1
  end_line: 930
  loc: 930
  verified_at: 2026-12-17T13:28:08Z
  note: the hidden-provider probe matrix as whole-text regressions, its controls and re-gate paths, and five
    strict xfails on GitHub #210 (0.2.8281).
- path: `tests/integration/melder/spellbook/test_spellmap_consumer_waits_for_its_provider_integration.py`
  start_line: 1
  end_line: 191
  loc: 191
  verified_at: 2026-11-16T20:46:17Z
  note: a SpellMap consumer bound before its provider waits as an unresolved input and melds once the provider
    is bound; conjure with the address empty (0.2.8303, #329).
- path: `tests/unit/melder/aether/test_frame_link_contract_profiles.py`
  start_line: 1
  end_line: 470
  loc: 470
  verified_at: 2026-11-08T15:26:53Z
  note: `FrameLinkContract`: selection, the owned-state teardown, cleaned reads, two-caller cleanups through the
    handshake, and #271's D1 and D2 pinned by `_LockReadHook` and `_CleanupBeforeAcquireLock` (0.2.8288).
- path: `tests/unit/melder/aether/test_frame_link_runtime_contracts.py`
  start_line: 1
  end_line: 256
  loc: 256
  verified_at: 2026-11-08T16:21:11Z
  note: `FrameLink`: identity, detached metadata, the owned-state teardown down to `_lock`, cleaned reads, the
    `_CoordinatedLock` stand-in and a two-caller cleanup through the handshake (0.2.8288). Remeasured 2026-11-08
    (it read 384): its `_LockReadHook` and D1 test went when the owner had FrameLink delete its lock again.
- path: `tests/component/melder/aether/test_rift_component_concurrent_attach_and_refresh.py`
  start_line: 1
  end_line: 271
  loc: 271
  verified_at: 2026-11-08T20:05:11Z
  note: GitHub #274's R4 and R5 on one thread: one contract and one budget count for two attaches, a removed
    attach's reservation given back, a refresh's fresh sets cleaned (0.2.8289; untracked when catalogued).
- path: `tests/component/melder/aether/test_rift_component_agents_and_teardown_do_not_deadlock.py`
  start_line: 1
  end_line: 1160
  loc: 1160
  verified_at: 2026-11-22T16:11:43Z
  note: GitHub #274's W5, W4, W6, C3 and R4's residual with daemon agent threads joined within 5 s: agent code
    runs outside Melder's locks, removals finish beside agents, no budget count left (0.2.8290-0.2.8291;
    untracked when catalogued); remeasured at 0.2.8301 (it read 939) after the removals waited at the Rift gate,
    the teardown counted 0 threads inside, and the public-door ordering test joined (9 tests); remeasured
    2026-11-22 (it read 1157) after the `execute_codegen` test took out the payload's `run_id` (GitHub #339).
- path: `tests/unit/melder/aether/test_nexus_orchestration_and_lifecycle.py`
  start_line: 1
  end_line: 744
  loc: 744
  verified_at: 2026-11-09T11:20:47Z
  note: Nexus orchestration over fakes; catalogued for `remove_rift`'s order - gate, mark, frame removal,
    unlocked teardown - after 0.2.8291 (18 tests, the other 17 not read by that pass); remeasured at 0.2.8301 (it
    read 728) after the gate drain joined the head of that order.
- path: `tests/component/melder/aether/test_rift_component_gate_drains_before_teardown.py`
  start_line: 1
  end_line: 1348
  loc: 1348
  verified_at: 2026-11-09T11:20:47Z
  note: GitHub #274 step 3, the Rift gate: a removal and a Nexus cleanup wait for the agents inside, newcomers are
    refused at once, a drain timeout keeps the Rift, a self-removal is not waited for, a thread inside passes its
    own gate, and an ACL refresh waits for a viewer read (0.2.8301; 13 tests, 23 cases; untracked when catalogued).
- path: `tests/unit/melder/aether/test_rift_gate_thread_tickets.py`
  start_line: 1
  end_line: 357
  loc: 357
  verified_at: 2026-11-09T11:20:47Z
  note: the RiftGate ticket model: re-entry while disabled or closed, one ticket per thread, a drain that skips the
    caller's own ticket, a quiet release after cleanup (0.2.8301; 5 tests; untracked when catalogued).
- path: `tests/unit/melder/aether/test_rift_gate.py`
  start_line: 1
  end_line: 237
  loc: 237
  verified_at: 2026-11-09T11:20:47Z
  note: RiftGate and RiftGateController contracts, catalogued at 0.2.8301 when its counts became threads inside and
    its drain tests moved their ticket to another thread (12 tests).

- path: `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_late_bind_marks.py`
  start_line: 1
  end_line: 180
  loc: 180
  verified_at: 2026-11-23T10:55:43Z
  note: the late-bind marks of SpellSystemStates: the flag and the published map, their clear and the unregistration
    that drops them, the thread-id type check, cleanup and sixteen concurrent marks (0.2.8316, #330; 10 tests,
    12 cases; written failing first).
- path: `tests/unit/melder/aether/dev_ops/change_control_manager/test_change_control_manager_bind_commit_compiles_nothing.py`
  start_line: 1
  end_line: 202
  loc: 202
  verified_at: 2026-12-14T21:39:03Z
  note: a bind's commit compiles nothing and undoes nothing; a notch's still compiled a never-compiled member until
    0.2.8334 (0.2.8328, #362; 6 tests; written failing first, three guards pass before and after). Since 0.2.8334
    (C15 of #209; it read 197) a notch's commit compiles none of its staged members either.
- path: `tests/unit/melder/aether/dev_ops/risk_manager/test_risk_manager_refresh_spellbook_flag.py`
  start_line: 1
  end_line: 170
  loc: 170
  verified_at: 2026-12-15T23:02:21Z
  note: `RiskManager.refresh_spellbook_flag` wrote the flag the risk sets call for, changed no risk set and wrote
    nothing for an unregistered conduit (0.2.8316, #330; 4 tests, 5 cases; written failing first). Since
    0.2.8335 (#372; it read 154) the method is removed and its 5 tests close a window's reason instead
    (`close_window_reason`): the flag the risk sets call for, False when nothing keeps it up, nothing for a
    conduit with no bucket, an empty id refused, a cleaned manager refusing.
- path: `tests/component/melder/spellbook/test_spellbook_component_failed_late_bind_stays_bound.py`
  start_line: 1
  end_line: 658
  loc: 658
  verified_at: 2026-12-10T01:39:36Z
  note: a late bind whose compile fails stays bound and broken - lone, in a bind block, compiled broken in its
    window, a second failure kind - its error says so, a retry collides, cleanup and rebind or fixing the cause
    recover it, the marks hold until the compile ran (0.2.8328, #362; 11 tests; written failing first).
- path: `tests/component/melder/aether/conduit/test_conduit_component_meld_refuses_open_late_bind.py`
  start_line: 1
  end_line: 398
  loc: 398
  verified_at: 2026-11-23T10:55:43Z
  note: another thread's meld of a late-bound spell, or of a consumer whose new plan reaches one, is refused until
    the bind commits - also after the binding thread melded it (the flag pin); the binding thread's own meld
    builds (0.2.8316, #330; 4 tests; written failing first).
- path: `tests/component/melder/aether/conduit/test_conduit_component_meld_by_spell_index_id.py`
  start_line: 1
  end_line: 561
  loc: 561
  verified_at: 2026-12-13T15:10:00Z
  note: a meld by SpellIndex id on the three doors - the active version, a notch followed, a borrowed index, the
    refusals, the parked spell_id miss text - and the Book's index-id map after every writer of `_spells`
    (0.2.8317, #346; 17 tests, 23 cases; written failing first).
- path: `tests/component/melder/spellbook/test_spellbook_component_spell_id_collision_and_registered_lookup.py`
  start_line: 1
  end_line: 214
  loc: 214
  verified_at: 2026-12-09T22:40:00Z
  note: both raise sites raise the typed error; `registered_spell_id` agrees with bind case by case (#356).
- path: `tests/component/melder/spellbook/test_spellbook_component_ensure_bound.py`
  start_line: 1
  end_line: 380
  loc: 380
  verified_at: 2026-12-06T15:01:03Z
  note: ensure_bound binds once and then finds; hits in the Book, parked, in another Book and across frames by the
    regime; no callback on a hit; racing threads; the posture; a refused late bind; check_if_bound (#358).
- path: `tests/component/melder/spellbook/test_spellbook_component_spell_id_registry.py`
  start_line: 1
  end_line: 312
  loc: 312
  verified_at: 2026-12-09T22:40:00Z
  note: one owner per spell_id, claimed at bind - before and after conjure, across frames and per frame, racing
    binds and `ensure_bound`, release by teardown, `cleanup_spell` and a refused bind, transfer (#361).
- path: `tests/component/melder/spellbook/test_spellbook_component_spell_id_integrity.py`
  start_line: 1
  end_line: 240
  loc: 240
  verified_at: 2026-12-09T22:40:00Z
  note: a second Book's duplicate is refused at its bind, in one frame and across frames; a parked version keeps
    its id (#361).
- path: `tests/component/melder/aether/test_aether_component_process_wide_spell_id_regime.py`
  start_line: 1
  end_line: 267
  loc: 267
  verified_at: 2026-12-09T22:40:00Z
  note: the spell-id regime across frames; eight racing binds admit exactly one (#361).
- path: `tests/unit/melder/aether/test_spell_id_registry.py`
  start_line: 1
  end_line: 98
  loc: 98
  verified_at: 2026-12-09T22:40:00Z
  note: `SpellIdRegistry` claim, release, move, cleanup and a sixteen-thread claim (#361).
- path: `tests/unit/melder/aether/dev_ops/change_control_manager/test_embargo_manager.py`
  start_line: 1
  end_line: 266
  loc: 266
  verified_at: 2026-12-09T22:40:00Z
  note: the embargo manager, its extension arbitration included (#361).
- path: `tests/component/melder/spellbook/test_spellbook_component_spell_cleanup_route.py`
  start_line: 1
  end_line: 677
  loc: 677
  verified_at: 2026-12-09T22:40:00Z
  note: one route retires a spell - the frame keeps an emptied Book's later spell ids, an ended index takes its
    creation gate, a moved version is admitted on its index's gate, a direct cleanup is `cleanup_spell`, and only
    a dynamic frame that can bind retires a spell one at a time (0.2.8318, #343; 21 tests, 35 cases).
- path: `tests/component/melder/aether/conduit/test_conduit_component_hard_retired_lesser_leaves_id_lookup.py`
  start_line: 1
  end_line: 215
  loc: 215
  verified_at: 2026-12-06T11:17:47Z
  note: a lesser torn down with `permanent_cleanup()` leaves its parent's registry and the id lookup, automatic and
    dynamic, beside a pool-returned control, a grandchild, five retirements, `cleanup_lesser_conduits()` and a
    root's teardown (0.2.8319, #354; 6 tests, 8 cases; written failing first).
- path: `tests/unit/melder/utilities/helpers/test_ulid_factory.py`
  start_line: 1
  end_line: 327
  loc: 327
  verified_at: 2026-12-09T13:16:31Z
  note: `new_ulid()` against the per-character encoding for a pinned clock and random source, the spec's extremes,
    the decoders, the random characters' evenness, one draw per 256 ids, a batch per thread, the reset seam, the
    fork guard (POSIX), the clock across milliseconds, a failed draw, live output and sixteen minting threads
    (0.2.8320, #355; 0.2.8326, #360; 13 tests, written failing first).
- path: `tests/unit/melder/aether/conduit/creations/test_managed_spell_quantity_elastic_retention.py`
  start_line: 1
  end_line: 432
  loc: 432
  verified_at: 2026-12-06T11:17:47Z
  note: an elastic pool sized by its Spell's five retention settings, their stretch, pressure window and decay on
    a fake clock, and the rebind that re-sizes it (0.2.8322, #351; 19 tests, 26 cases).
- path: `tests/unit/melder/spellbook/bind/test_bind_spell_id_for.py`
  start_line: 1
  end_line: 70
  loc: 70
  verified_at: 2026-12-06T15:01:03Z
  note: `Bind.spell_id_for` equals the inspector's id for every kind of target, again from the memo; a cleaned Bind
    refuses (#358).
- path: `tests/unit/melder/spellbook/bind/test_bind_elastic_retention_options.py`
  start_line: 1
  end_line: 386
  loc: 386
  verified_at: 2026-12-06T11:17:47Z
  note: the five retention settings at the Bind seam: normalization, the range boundaries, each refusal before a
    Spell exists, and one spell_id whatever the settings (0.2.8322, #351; 16 tests, 78 cases).
- path: `tests/unit/melder/spellbook/test_spell_elastic_retention_options.py`
  start_line: 1
  end_line: 177
  loc: 177
  verified_at: 2026-12-06T11:17:47Z
  note: the Spell's five read-only retention properties, out of `metadata`, in the binding manifest, refusing a
    cleaned Spell (0.2.8322, #351; 6 tests, 14 cases).
- path: `tests/unit/melder/spellbook/test_scan_bind_elastic_retention_options.py`
  start_line: 1
  end_line: 235
  loc: 235
  verified_at: 2026-12-06T11:17:47Z
  note: `scan_bind` storing, reserving and replaying the five settings, through a stub Book and a real one
    (0.2.8322, #351; 8 tests, 12 cases).
- path: `tests/unit/melder/spellbook/test_spellbinder_elastic_retention_options.py`
  start_line: 1
  end_line: 120
  loc: 120
  verified_at: 2026-12-06T11:17:47Z
  note: `SpellBinder.as_managed_spell_quantity` staging the five settings under their bind names (0.2.8322, #351;
    5 tests).
- path: `tests/component/melder/aether/conduit/test_conduit_component_ensure_bound_facade.py`
  start_line: 1
  end_line: 114
  loc: 114
  verified_at: 2026-12-06T15:01:03Z
  note: the Conduit's `ensure_bound` and `check_if_bound`: the root's answers, a lesser's refusal and answer, the
    posture refusal, a cleaned conduit (#358; 5 tests).
- path: `tests/component/melder/aether/conduit/test_conduit_component_managed_elastic_retention.py`
  start_line: 1
  end_line: 271
  loc: 271
  verified_at: 2026-12-06T11:17:47Z
  note: an elastic binding's retention through a real dynamic Book: the composed pool, a burst with and without a
    pressure window, a rebind, a staged version, a refused setting (0.2.8322, #351; 6 tests).

- path: `tests/component/melder/aether/conduit/test_conduit_component_root_teardown_gates.py`
  start_line: 1
  end_line: 410
  loc: 410
  verified_at: 2026-12-12T13:18:04Z
  note: a root's teardown releases its Book's index gates - a parked-only index's included - leaves a
    lender's gate open, lets a meld already inside finish, refuses a lesser's meld and a borrower's meld of the
    lender's spell during the wait and goes ahead after about one second (0.2.8331, C10 of #209; 7 tests; six
    written failing first, the borrower case checked against a mutant).

- path: `tests/component/melder/aether/conduit/test_conduit_component_failed_transfer_rollback_reports.py`
  start_line: 1
  end_line: 342
  loc: 342
  verified_at: 2026-12-13T09:13:42Z
  note: a failed transfer whose rollback cannot move one of three parked versions back moves the others back and
    reports the one left - a note on the original error, a critical incident with the repair, one ERROR line; the
    repair by spell_id keeps the owner's index alive; a completed rollback reports nothing new (0.2.8332, C11 of
    #209; 6 tests; written failing first).

- path: `tests/component/melder/aether/conduit/test_conduit_component_cleanup_spell_by_spell_id.py`
  start_line: 1
  end_line: 252
  loc: 252
  verified_at: 2026-12-13T09:13:42Z
  note: `cleanup_spell(spell_id=...)` retires a parked and an active sole version as `spell=` does, and refuses
    both, neither, a str given as `spell`, a non-str spell_id and a spell_id its Book does not own with nothing
    changed (0.2.8332, C11 of #209; 7 tests, 8 cases; written failing first).

- path: `tests/component/melder/aether/conduit/test_conduit_component_borrower_melds_lender_notched_version.py`
  start_line: 1
  end_line: 175
  loc: 175
  verified_at: 2026-12-13T14:36:07Z
  note: after a lender's notch to a version it staged after conjure and never melded, an index-link borrower builds
    it at its first meld by spell_id, class, name and index id, and again; a borrower granted the parked version
    builds it by spell_id; the lender's own meld is unchanged (0.2.8333, C9 of #209; 3 tests, 6 cases; the five
    borrower cases written failing first).

- path: `tests/component/melder/aether/conduit/test_conduit_component_notch_check_holds_other_melds.py`
  start_line: 1
  end_line: 257
  loc: 257
  verified_at: 2026-12-14T21:39:03Z
  note: a meld issued on another thread while a notch's structural check is held open waits for the notch, then
    builds the sound version or raises the broken one's report, the notch standing (0.2.8334, C15 of #209; 2
    tests; the broken case failing first).
- path: `tests/component/melder/aether/conduit/test_conduit_component_reactivated_grant_wakes_refused_consumer.py`
  start_line: 1
  end_line: 151
  loc: 151
  verified_at: 2026-12-16T11:10:56Z
  note: a borrower's consumer refused while its granted copy was parked by the lender's notch away builds the copy
    again once the notch back makes it active (0.2.8336, C14 of #209; 1 test; written failing first).
- path: `tests/component/melder/aether/conduit/test_conduit_component_cleanup_spell_leaves_other_spells_working.py`
  start_line: 1
  end_line: 217
  loc: 217
  verified_at: 2026-12-22T19:07:23Z
  note: cleaning up one spell leaves every other spell of its Book working, whatever the bind order (0.2.8346,
    #384; 3 tests, 5 cases; four failing first).
- path: `tests/component/melder/aether/conduit/test_conduit_component_check_goes_through_the_gates.py`
  start_line: 1
  end_line: 526
  loc: 526
  verified_at: 2026-12-22T22:48:25Z
  note: a check of the whole Book beside melds, other checks, a borrowing Book, constructors that meld or check, a
    rebuild that does not end and a cleanup; and in an automatic frame (0.2.8347, #392; 11 tests).
- path: `tests/unit/melder/aether/dev_ops/risk_manager/test_risk_manager_reasons.py`
  start_line: 1
  end_line: 980
  loc: 980
  verified_at: 2026-12-15T23:02:21Z
  note: the RiskManager's reasons, its locked flag write and the lineage-settled announcement (0.2.8335, #372;
    37 tests).
- path: `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_dependents_of.py`
  start_line: 1
  end_line: 274
  loc: 274
  verified_at: 2026-12-16T17:59:22Z
  note: `dependents_of` and `owner_spellbook_id`, the registry's read-only reads (0.2.8335, #372; 10 tests).
- path: `tests/unit/melder/aether/dev_ops/incident_manager/test_incident_manager_lifecycle.py`
  start_line: 1
  end_line: 847
  loc: 847
  verified_at: 2026-12-15T23:02:21Z
  note: the incident lifecycle: open, refresh, convert, link, resolve, retain, list (0.2.8335, #372; 30 tests).
- path: `tests/unit/melder/aether/dev_ops/incident_manager/test_incident_manager_root_cause_of.py`
  start_line: 1
  end_line: 134
  loc: 134
  verified_at: 2026-12-15T23:02:21Z
  note: `IncidentManager.root_cause_of`'s four sources in order (0.2.8335, #372; 5 tests).
- path: `tests/unit/melder/aether/dev_ops/incident_manager/test_incident_record.py`
  start_line: 1
  end_line: 184
  loc: 184
  verified_at: 2026-12-15T23:02:21Z
  note: `IncidentRecord` frozen and detached, `value_details` keeping values only (0.2.8335, #372; 9 tests).
- path: `tests/unit/melder/aether/dev_ops/change_control_manager/test_change_control_manager_change_records.py`
  start_line: 1
  end_line: 288
  loc: 288
  verified_at: 2026-12-15T23:02:21Z
  note: the change-record queue and `ChangeRecord` (0.2.8335, #372; 11 tests).
- path: `tests/unit/melder/aether/dev_ops/change_control_manager/test_transaction_mediator_change_records.py`
  start_line: 1
  end_line: 573
  loc: 573
  verified_at: 2026-12-15T23:02:21Z
  note: one change record at every root end, on every exit path (0.2.8335, #372; 13 tests).
- path: `tests/unit/melder/spellbook/test_bind_window.py`
  start_line: 1
  end_line: 178
  loc: 178
  verified_at: 2026-12-15T23:02:21Z
  note: `BindWindow`, the record of one bind window (0.2.8335, #372, C16 of #209; 6 tests).
- path: `tests/unit/melder/aether/conduit/test_conduit_list_incidents.py`
  start_line: 1
  end_line: 107
  loc: 107
  verified_at: 2026-12-17T13:28:08Z
  note: `Conduit._list_incidents` over a stub frame (0.2.8335, #372; private since 0.2.8338, #380; 5 tests, it read 7).
- path: `tests/unit/melder/aether/conduit/test_conduit_validate_pending.py`
  start_line: 1
  end_line: 290
  loc: 290
  verified_at: 2026-12-17T14:48:54Z
  note: `Conduit._validate_pending` over stubs: the batch, its one error (0.2.8335, #372; private since 0.2.8338,
  #380; 9 tests, it read 10 with the refusals now in `test_rift_devops_system.py`).
- path: `tests/unit/melder/aether/conduit/test_conduit_untyped_end_transaction.py`
  start_line: 1
  end_line: 134
  loc: 134
  verified_at: 2026-12-15T23:02:21Z
  note: an untyped `Conduit.end_transaction()` routed to the Book's bind end (0.2.8335, #372; 6 tests).
- path: `tests/unit/melder/aether/conduit/test_conduit_change_records.py`
  start_line: 1
  end_line: 294
  loc: 294
  verified_at: 2026-12-15T23:02:21Z
  note: `cleanup_spell`'s own change record (0.2.8335, #372; 10 tests).
- path: `tests/unit/melder/aether/conduit/test_conduit_validate_resolution_incidents.py`
  start_line: 1
  end_line: 327
  loc: 327
  verified_at: 2026-12-22T22:48:25Z
  note: `validate_resolution()` recording its broken spells, producer P7 (0.2.8335, #372; 6 tests); since 0.2.8347
    (#392; it read 325) an automatic frame runs no phase.
- path: `tests/unit/melder/aether/conduit/meld/test_meld_incident_producers.py`
  start_line: 1
  end_line: 974
  loc: 974
  verified_at: 2026-12-17T13:28:08Z
  note: the meld gate's producers P3-P5, C4, U25 and the full target pass (0.2.8335, #372; 21 tests).
- path: `tests/component/melder/aether/conduit/test_conduit_component_list_incidents.py`
  start_line: 1
  end_line: 234
  loc: 234
  verified_at: 2026-12-17T13:28:08Z
  note: `_list_incidents` in a real frame: order, Book scope, a lesser, status, records (0.2.8335, #372; 6 tests).
- path: `tests/component/melder/aether/conduit/test_conduit_component_meld_gate_incidents.py`
  start_line: 1
  end_line: 452
  loc: 452
  verified_at: 2026-12-17T13:28:08Z
  note: the meld gate's incidents in a real dynamic frame, the warm path untouched (0.2.8335, #372; 6 tests).
- path: `tests/component/melder/aether/conduit/test_conduit_component_validate_resolution_incidents.py`
  start_line: 1
  end_line: 249
  loc: 249
  verified_at: 2026-12-17T13:28:08Z
  note: `validate_resolution()`'s incidents in a real dynamic frame (0.2.8335, #372; 4 tests).
- path: `tests/component/melder/aether/conduit/test_conduit_component_validate_pending.py`
  start_line: 1
  end_line: 432
  loc: 432
  verified_at: 2026-12-17T14:48:54Z
  note: `_validate_pending` in a real dynamic frame, the direct meld's known limit included (0.2.8335, #372; 6 tests).
- path: `tests/component/melder/aether/conduit/test_conduit_component_untyped_bind_end.py`
  start_line: 1
  end_line: 207
  loc: 207
  verified_at: 2026-12-17T13:28:08Z
  note: a conduit's bind window ended untyped, as the typed end (0.2.8335, #372; 3 tests).
- path: `tests/component/melder/aether/dev_ops/spell_system_states/test_validation_flag_reasons_component.py`
  start_line: 1
  end_line: 182
  loc: 182
  verified_at: 2026-12-15T23:02:21Z
  note: the Book flag follows the RiskManager's reasons in a real frame (0.2.8335, #372; 3 tests).
- path: `tests/component/melder/spellbook/test_spellbook_component_bind_window_per_request.py`
  start_line: 1
  end_line: 951
  loc: 951
  verified_at: 2026-12-15T23:02:21Z
  note: one record, reason and set of marks per bind window; the C16 interleavings (0.2.8335, #372; 14 tests).
- path: `tests/component/melder/spellbook/test_spellbook_component_late_bind_and_notch_incidents.py`
  start_line: 1
  end_line: 976
  loc: 976
  verified_at: 2026-12-15T23:02:21Z
  note: the late bind's and the notch's incidents, pinned to the owning Book (0.2.8335, #372; 16 tests).
- path: `tests/integration/melder/aether/test_aether_integration_change_records.py`
  start_line: 1
  end_line: 263
  loc: 263
  verified_at: 2026-12-17T13:28:08Z
  note: a real frame's change records in order, checks leaving none, the 256 bound (0.2.8335, #372; 3 tests).
- path: `tests/unit/melder/aether/test_rift_devops_system.py`
  start_line: 1
  end_line: 530
  loc: 530
  verified_at: 2026-12-17T13:28:08Z
  note: `RiftDevOpsSystem`: its ids, argument refusals, pass-through and cleanup (0.2.8338, #380; 13 tests, 37 cases).
- path: `tests/unit/melder/aether/test_command_system_devops_commands.py`
  start_line: 1
  end_line: 906
  loc: 906
  verified_at: 2026-12-17T14:48:54Z
  note: the room DevOps commands: lists, schemas, refusals, results, the lock release (0.2.8338, #380; 15 tests,
  30 cases since 0.2.8339, when the capability room gained `devops_validate_pending`; 27 before).
- path: `tests/component/melder/aether/test_rift_devops_commands_component.py`
  start_line: 1
  end_line: 420
  loc: 420
  verified_at: 2026-12-17T14:48:54Z
  note: the DevOps room commands in real Nexus rooms over a dynamic frame (0.2.8338, #380; 5 tests, 8 cases; the
  capability room runs the owed check since 0.2.8339).
- path: `tests/component/melder/aether/test_aether_component_frame_doors_plane_claims.py`
  start_line: 1
  end_line: 304
  loc: 304
  verified_at: 2026-12-19T23:39:29Z
  note: Aether's two frame doors against a held `world` claim and a load's admitted threads (0.2.8340, C17 of #209;
  7 tests); since 0.2.8341 (#382) a birth nested under the claim's session and a refused birth's identity cleaned
  (9 tests; it read 256).
- path: `tests/component/melder/aether/aetheric_mediator/test_aetheric_mediator_nested_transactions_component.py`
  start_line: 1
  end_line: 316
  loc: 316
  verified_at: 2026-12-20T07:39:29Z
  note: nested transactions on a real plane with test-only strategies: the same identity's join claims its plan,
  `existing_request_id` nests another identity, refusals at once, `get_active_session`, the depth put back when the
  extension raises (0.2.8341, #382; 9 tests; it read 288 lines and 8 tests before the depth-restore test).
- path: `tests/unit/melder/aether/aetheric_mediator/test_claim_table_extend_unit.py`
  start_line: 1
  end_line: 150
  loc: 150
  verified_at: 2026-12-19T23:39:29Z
  note: `ClaimTable.try_extend`: covered scopes skipped, free ones granted, another holder's claim and an upgrade
  refused all or nothing (0.2.8341, #382; 6 tests).
- path: `tests/integration/melder/crystallizer/test_load_plane_claims_integration.py`
  start_line: 1
  end_line: 501
  loc: 501
  verified_at: 2026-12-19T22:08:40Z
  note: real checkpoint and formation loads holding their plane claims, paused after load authority (0.2.8340, C17
  of #209; 9 tests).

## Diagrams
### ASCII Component Diagram (C3/C2)
```text
[CI: test-runtime.yml -> run_runtime_tests.py]   (free-threaded gate before + after)
        |
        v
[pytest + pyproject]
        |
        v
[conftest bootstrap]
        |
        v
[shared helpers] ----> [unit suite]
        |              [component suite]
        |              [integration suite]
        |
        +--> [frame-posture support]
        +--> [codegen/compiler helpers]
        +--> [viewer matrix support]
        +--> [static Rift bench]
        +--> [capability Rift bench]
        +--> [synthetic-module experiment benches]

[mocks] feed spellbook and crystallizer test lanes
[unit/github_workflows, llm_support, architecture_and_design] test repository tooling
[experimentation + experiments/cprofile_testing] local only; CI never runs them
```

### Mermaid Component Diagram (C3/C2)
```mermaid
graph TD
  CI["CI: run_runtime_tests.py"] -->|"unit, component, integration"| P
  P["pytest / pyproject"] --> C["conftest bootstrap"]
  C --> SH["shared helpers"]
  SH --> U["unit suite"]
  SH --> CP["component suite"]
  SH --> I["integration suite"]
  SH --> FP["frame-posture support"]
  SH --> CG["codegen/compiler helpers"]
  SH --> VM["viewer matrix support"]
  SH --> SR["StaticRiftJsonBench"]
  SH --> CR["CapabilityRiftJsonBench"]
  SH --> EX["synthetic-module experiment benches"]
  M["tests/mocks"] --> U
  M --> CP
  EX -.->|"imported as cases"| CP
  EX -.-> I
  RT["repository tooling tests"] --> U
  LOC["experimentation probes (local pytest only)"] -.-> EX
```

## Information Sources
- `tests/unit/melder/spellbook/bind/test_lifetime_enums_strenum_657.py`
- `tests/component/melder/aether/conduit/test_transaction_type_compatibility_657.py`
- `tests/unit/melder/spellbook/spell_compiler/test_socket_kind_strenum_657.py`
- `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_state_strenum_657.py`
- `tests/unit/melder/aether/dev_ops/change_control_manager/test_devops_transaction_type_strenum_657.py`
- `tests/unit/melder/aether/aetheric_mediator/test_claim_mode_strenum_657.py`
- `tests/integration/melder/crystallizer/test_crystallizer_restore_integration.py`
- `tests/integration/melder/crystallizer/test_restore_spellframe_kind_integration.py`
- `tests/unit/melder/aether/test_nexus_rift_enum_strings_657.py`
- `tests/unit/melder/aether/test_nexus_configuration_enums_657.py`
- `tests/integration/melder/crystallizer/test_nexus_config_enum_persistence_657.py`
- `tests/unit/melder/spellbook/spellframe_kind/test_spellframe_kind_strenum_657.py`
- `tests/unit/melder/mutation_research/research_set/test_research_enum_strings_657.py`
- `tests/unit/melder/aether/aetheric_mediator/test_participation_enum_strings_657.py`
- `tests/unit/melder/aether/aetheric_mediator/test_session_enum_strings_657.py`
- `tests/unit/melder/aether/aetheric_mediator/test_scope_prefix_strings_657.py`
- `tests/unit/melder/aether/aetheric_mediator/test_admission_reason_strings_657.py`
- `tests/unit/melder/utilities/helpers/test_general_helpers.py`
- `tests/unit/melder/test_cleaned_enum_contracts_656.py`
- `tests/integration/melder/crystallizer/test_cleaned_record_names_656.py`
- `tests/unit/melder/aether/test_conduit_cloud.py`
- `tests/integration/melder/aether/test_aether_integration_cluster_transactions_concurrency.py`
- `tests/unit/melder/aether/aetheric_mediator/test_aetheric_mediator_unit.py`
- `tests/unit/melder/aether/aetheric_mediator/test_claim_table_extend_unit.py` (0.2.8341)
- `tests/component/melder/aether/aetheric_mediator/test_aetheric_mediator_nested_transactions_component.py` (0.2.8341)
- `tests/integration/melder/spellbook/test_spellbook_qualified_same_name_regressions.py`
- `tests/unit/melder/spellbook/spell_crafter/validation/strategies/test_duplicate_spell_name_strategy.py`
- `pyproject.toml`
- `tests/conftest.py`
- `.github/scripts/run_runtime_tests.py`
- `.github/workflows/test-runtime.yml`
- `tests/unit/github_workflows/conftest.py`
- `tests/unit/github_workflows/test_candidate_provenance.py`
- `.github/scripts/testpypi_provenance.py`
- `.github/workflows/release-candidate.yml`
- `tests/unit/github_workflows/test_release_provenance.py`
- `.github/scripts/pypi_provenance.py`
- `.github/workflows/python-publish.yml`
- `tests/unit/melder/aether/conduit/conftest.py`
- `tests/unit/melder/test_system_document_view.py`
- `tests/unit/melder/test_melder_registration_guard.py`
- `tests/unit/melder/spellbook/spell_compiler/phases/test_compiler_pool_snapshot_reads.py`
- `tests/unit/melder/spellbook/test_scan_bind_option_parity.py`
- `tests/component/melder/spellbook/test_scan_bind_parity_component.py`
- `tests/integration/melder/multithreading/test_contract_mutation_during_meld_resolution_integration.py`
- `tests/unit/melder/crystallizer/crystal_analysis/test_custody_boundary_characterization.py`
- `tests/unit/melder/crystallizer/crystal_analysis/test_crystal_analyzer_pass_dedup.py`
- `tests/unit/melder/crystallizer/crystal_analysis/test_module_answer_cache.py`
- `tests/unit/melder/spellbook/bind/test_internal_registration_identity.py`
- `tests/integration/melder/crystallizer/test_recorded_leaf_source_read_integration.py`
- `tests/integration/melder/mutation_research/test_research_lane_runtime_isolation_integration.py`
- `tests/integration/melder/aether/test_codegen_core_boundary_integration.py`
- `tests/experiments/cprofile_testing/README.md`
- `src/melder/aether/spellbook/spellbook.py` (`Spellbook._aether`, the one `ClassVar` Aether cache)
- `src/melder/nexus/rift/command_system/command_system.py` (`CommandSystem._aether`)
- `src/melder/nexus/rift/frame_viewer/static_frame_viewer.py` (`StaticFrameViewer._aether`)
- module docstrings and test names of every file cited in a `Protects:` line (read 2026-09-26)
- `tests/_annotation_audit_support.py`
- `tests/unit/melder/test_annotation_integrity.py`
- `tests/_frame_posture_test_support.py`
- `tests/_codegen_system_support.py`
- `tests/component/INFO.MD`
- `tests/_nexus_viewer_matrix_support.py`
- `tests/component/melder/spellbook/compiler_test_helpers.py`
- `tests/component/melder/spellbook/spell_compiler_runtime_test_support.py`
- `tests/experimentation/unittest_synthetic_module_edge_cases_testbench.py`
- `tests/experimentation/physical_to_synthetic_module_swap_semantics_testbench.py`
- `tests/integration/melder/aether/test_nexus_frame_surface_projection_integration.py`
- `tests/integration/melder/aether/test_nexus_viewer_extended_surface_integration_matrix.py`
- `tests/integration/melder/aether/rift/static_rift_json_testbench_support.py`
- `tests/integration/melder/aether/rift/capability_rift_json_testbench_support.py`
- `tests/integration/melder/aether/rift/test_static_rift_json_testbench_integration.py`
- `tests/integration/melder/aether/rift/test_capability_rift_json_testbench_integration.py`
- `tests/unit/melder/crystallizer/test_crystallizer.py`
- `tests/unit/melder/mutation_research/test_mutation_research_root.py`
- `tests/unit/melder/mutation_research/research_set/test_research_set_lazy_ring.py`
- `tests/unit/melder/mutation_research/test_mutation_research_twin_views.py`
- `tests/component/melder/crystallizer/test_spell_crystal_component.py`
- `tests/component/melder/mutation_research/test_mutation_research_root_component.py`
- `tests/integration/melder/crystallizer/test_spell_crystal_integration.py`
- `tests/integration/melder/mutation_research/test_mutation_research_root_integration.py`
- `tests/mocks/crystallizer/spell_crystal_harness.py`
- `tests/mocks/crystallizer/synthetic_module_harness.py`
- `tests/unit/melder/aether/test_nexus.py`
- `tests/unit/melder/aether/test_rift_runtime_contracts.py`
- `tests/unit/melder/aether/test_workstation.py`
- `tests/unit/melder/aether/test_command_system_direct.py`
- `tests/integration/melder/aether/test_aether_named_lesser_lookup.py`
- `tests/integration/melder/aether/test_aether_frame_lookups.py`
- `tests/unit/melder/aether/test_configuration_read_accessors.py`
- module docstrings, test names and test docstrings of the 28 managed-spell files below, the bodies of
  the two multithreaded ones, and the CR-insensitive diffs of the eight changed files after them
  (read 2026-10-15)
- `tests/unit/melder/aether/conduit/creations/test_managed_spell_quantity.py`
- `tests/unit/melder/aether/conduit/creations/test_managed_spell_quantity_multithreaded.py`
- `tests/unit/melder/aether/conduit/creations/test_creations_managed_quantities.py`
- `tests/unit/melder/aether/conduit/creations/test_creations_discard_managed_quantity.py`
- `tests/unit/melder/aether/conduit/creations/test_release_managed_spell.py`
- `tests/unit/melder/aether/conduit/creations/test_release_managed_spell_multithreaded.py`
- `tests/unit/melder/aether/conduit/creations/test_managed_spell_lease.py`
- `tests/unit/melder/aether/conduit/meld/test_meld_doors_managed_spell_quantity.py`
- `tests/unit/melder/aether/conduit/conduit_ward/transfer/test_transfer_of_ownership_owner_stamps.py`
- `tests/unit/melder/aether/test_static_rooms_managed_spell_quantity.py`
- `tests/unit/melder/crystallizer/test_spell_crystal_managed_options.py`
- `tests/unit/melder/spellbook/bind/test_bind_managed_spell_options.py`
- `tests/unit/melder/spellbook/bind/test_spell_index_selected_probe.py`
- `tests/unit/melder/spellbook/spell_compiler/shared_assets/test_site_plan_lowering_managed.py`
- `tests/unit/melder/spellbook/spell_compiler/test_managed_dispense_seams.py`
- `tests/unit/melder/spellbook/test_existence_managed_spell_quantity.py`
- `tests/unit/melder/spellbook/test_scan_bind_managed_options.py`
- `tests/unit/melder/spellbook/test_spell_managed_quantity_stamp.py`
- `tests/unit/melder/spellbook/test_spell_managed_spell_options.py`
- `tests/unit/melder/spellbook/test_spellbinder_managed_options.py`
- `tests/unit/melder/utilities/custom_exceptions/test_managed_spell_exhausted_error.py`
- `tests/unit/melder/utilities/custom_exceptions/test_spell_id_collision_error.py`
- `tests/component/melder/spellbook/test_spellbook_component_spell_id_collision_and_registered_lookup.py`
- `tests/component/melder/spellbook/test_spellbook_component_spell_id_registry.py`
- `tests/unit/melder/aether/test_spell_id_registry.py`
- `tests/component/melder/aether/conduit/test_conduit_component_managed_spell_quantity.py`
- `tests/integration/melder/conduit/test_conduit_integration_managed_quantity_pool.py`
- `tests/integration/melder/conduit/test_conduit_integration_managed_spell_quantity.py`
- `tests/integration/melder/conduit/test_conduit_integration_release_managed_spell.py`
- `tests/integration/melder/conduit/test_conduit_integration_managed_transfer.py`
- `tests/integration/melder/conduit/test_conduit_integration_managed_settings_rebind.py`
- `tests/integration/melder/crystallizer/test_managed_spell_options_record_integration.py`
- `tests/integration/melder/spellbook/test_managed_bind_options_integration.py`
- `tests/component/melder/aether/conduit/test_conduit_component_purge.py`
- `tests/component/melder/aether/conduit/test_conduit_component_probe_and_purge_reach_every_version.py`
- `tests/integration/melder/conduit/test_conduit_integration_probe_and_purge_during_notches.py`
- `tests/component/melder/aether/conduit/test_conduit_component_rebind_while_old_objects_are_alive.py`
- `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_non_resolvable.py`
- `tests/unit/melder/aether/dev_ops/risk_manager/test_risk_manager_non_resolvable.py`
- `tests/component/melder/aether/dev_ops/spell_system_states/test_non_resolvable_validation_flag_component.py`
- `tests/unit/melder/aether/conduit/test_conduit_facade.py`
- `tests/unit/melder/spellbook/spell_compiler/test_codegen_plan_discovery_core.py`
- `tests/unit/melder/spellbook/spell_compiler/test_generalized_specializer_wrapper.py`
- `tests/unit/melder/spellbook/spell_compiler/test_spell_artifact_processor_core.py`
- `tests/unit/melder/spellbook/spell_crafter/system/validation/test_scope_ordering_strategy.py`
- `tests/unit/melder/spellbook/test_resolution_style_matrix.py`
- `tests/unit/melder/test_package_public_surface.py`
- `tests/unit/melder/spellbook/test_spellbook_creation_system_parked_versions.py`
- `tests/integration/melder/spellbook/test_spellbook_integration_parked_before_conjure.py`
- `tests/integration/melder/spellbook/test_cache_schema_version_integration.py`
- `tests/unit/melder/aether/conduit/test_conduit_notch_target.py`
- `tests/integration/melder/aether/conduit/test_notch_spell_by_id_integration.py`
- `tests/unit/melder/aether/conduit/test_conduit_index_move_target.py`
- `tests/integration/melder/aether/conduit/test_index_moves_by_spell_id_integration.py`
- `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_dependent_walk.py`
- `tests/integration/melder/conduit/test_conduit_integration_notch_revalidation.py`
- `tests/unit/melder/aether/conduit/meld/test_meld.py`
- `tests/unit/melder/spellbook/test_spellbook.py`
- `tests/unit/melder/utilities/custom_exceptions/test_spellbook_validation_error.py`
- `tests/unit/melder/spellbook/spell_crafter/validation/strategies/test_contract_provider_presence_strategy.py`
- `tests/unit/melder/spellbook/spell_compiler/phases/test_compiler_phase_4.py`
- `tests/component/melder/spellbook/test_spellbook_component_structural_snapshot_parity.py`
- `tests/integration/melder/aether/conduit/test_spell_index_meld_and_contract_lifecycle.py`
- `tests/unit/melder/aether/test_command_system_spell_id_lookups.py`
- `tests/component/melder/spellbook/test_spellbook_component_find_spell_by_spell_id.py`
- `tests/integration/melder/aether/conduit/test_spell_id_lookup_returns_that_spell_integration.py`
- `tests/integration/melder/aether/rift/test_rift_spell_id_lookups_return_that_spell_integration.py`
- `tests/integration/melder/spellbook/test_direct_cleanup_refuses_active_member_with_parked_versions_integration.py`
- `tests/integration/melder/spellbook/test_separated_version_is_known_to_its_frame_integration.py`
- `tests/integration/melder/spellbook/test_book_teardown_retires_parked_versions_integration.py`
- `tests/integration/melder/aether/conduit/test_cleanup_releases_contracts_integration.py`
- `tests/component/melder/spellbook/test_spellbook_component_dispose_spell_releases_contracts_first.py`
- `tests/component/melder/spellbook/test_spellbook_component_staged_version_keeps_active_signature.py`
- `tests/integration/melder/aether/conduit/test_notch_refused_at_commit_integration.py`
- `tests/unit/melder/utilities/custom_exceptions/test_spellbook_validation_error_preface.py`
- direct filesystem inventory of `tests/`
- `tests/_spell_identity_test_support.py`
- `tests/unit/melder/spellbook/bind/test_spell_code_digest.py`
- `tests/unit/melder/spellbook/bind/test_spell_code_digest_libraries.py`
- `tests/unit/melder/spellbook/bind/test_binding_manifest.py`
- `tests/unit/melder/crystallizer/test_spell_crystal_binding_hash.py`
- `tests/component/melder/spellbook/test_spellbook_component_spell_identity.py`
- `tests/integration/melder/crystallizer/test_ordered_disposal_replay.py`
- `tests/component/melder/aether/conduit/test_conduit_component_many_child_belongs_to_the_scope_that_built_it.py`
- `tests/integration/melder/conduit/test_conduit_integration_many_child_belongs_to_the_scope_that_built_it.py`
- `tests/integration/melder/conduit/test_conduit_integration_holder_cleanup_leaves_its_many_children.py`
- `tests/unit/melder/aether/test_frame_acl_codegen_validation_profiles.py`
- `tests/unit/melder/aether/test_codegen_system_unit_matrix.py`
- `tests/unit/melder/aether/test_codegen_namespace_runtime_unit_matrix.py`
- `tests/component/melder/spellbook/test_spellbook_component_index_keeps_its_first_binding.py`
- `tests/unit/melder/spellbook/bind/test_spell_index_binding_signature.py`
- `tests/unit/melder/aether/test_lookup_container_repoint.py`
- `tests/integration/melder/crystallizer/test_graft_merge_keeps_the_target_binding_integration.py`
- `tests/unit/melder/crystallizer/persistence/test_record_version_and_json_contract.py`
- `tests/component/melder/aether/conduit/test_conduit_component_store_slots_by_binding.py`
- `tests/unit/melder/aether/conduit/creations/test_creations_store_slots.py`
- `tests/unit/melder/spellbook/test_spell_store_key.py`
- `tests/unit/melder/spellbook/spell_compiler/shared_assets/test_store_key_emission.py`
- the first seven files below read whole; the next one in its stubs and its six refused-save cases; the
  converted handshake test of each of the two after it and the single-threaded stand-ins of the next two read
  in their test functions; the 30 converted files found by their `CleanupRecheckHandshake` call sites;
  `FrameLinkContract.cleanup` read in src (2026-11-08)
- `tests/_cleanup_recheck_support.py`
- `tests/unit/melder/utilities/test_caching_system_refused_save.py`
- `tests/component/melder/aether/conduit/test_conduit_component_refused_cache_save_does_not_fail_meld.py`
- `tests/integration/melder/conduit/test_conduit_integration_windows_held_cache_bundle.py`
- `tests/component/melder/spellbook/test_spellbook_component_notch_seam_checks_incoming_first.py`
- `tests/unit/melder/test_package_ships_no_scratch_modules.py`
- `tests/unit/architecture_and_design/test_lifetime_pages_name_every_existence_member.py`
- `tests/unit/architecture_and_design/test_source_follows_the_code_rules.py`
- `tests/unit/melder/spellbook/test_cache_runtime_verification.py`
- `tests/unit/melder/aether/test_frame_link_contract_profiles.py`
- `tests/unit/melder/aether/dev_ops/change_control_manager/test_conflict_manager.py`
- `tests/unit/melder/aether/test_frame_link_runtime_contracts.py`
- `tests/unit/melder/aether/test_rift_space.py`
- `src/melder/nexus/rift/frame_link/frame_link_contract.py` (`FrameLinkContract.cleanup`)
- the next 30 files read whole, their tests and cases counted by `pytest --collect-only` with nothing run;
  the C4 test of `tests/integration/melder/conduit/test_conduit_integration_notch_revalidation.py` and its
  version at 0.2.8278; the two src files after them read where they define `ChangeTransactionType` and where
  the mediator builds a request (2026-11-08)
- `tests/_one_active_spell_per_address_support.py`
- `tests/unit/melder/aether/aetheric_mediator/test_transaction_type_strenum_657.py`
- `tests/unit/melder/aether/conduit/conduit_ward/contract/test_contract_enums_strenum_657.py`
- `tests/unit/melder/aether/conduit/conduit_ward/test_permission_policy_strenum_657.py`
- `tests/unit/melder/aether/dev_ops/change_control_manager/test_devops_claim_mode_strenum_657.py`
- `tests/unit/melder/aether/dev_ops/incident_manager/test_incident_enums_strenum_657.py`
- `tests/unit/melder/aether/dev_ops/spell_system_states/test_change_reason_strenum_657.py`
- `tests/unit/melder/spellbook/spell_crafter/dag/test_target_kind_strenum_657.py`
- `tests/unit/melder/spellbook/spell_crafter/spell_examiner/profiles/test_binding_kind_strenum_657.py`
- `tests/unit/melder/spellbook/spell_crafter/spell_examiner/spell_requirements_finder/test_parameter_di_shape_strenum_657.py`
- `tests/unit/melder/spellbook/spell_crafter/system/test_diagnostic_severity_strenum_657.py`
- `tests/unit/melder/spellbook/test_spell_type_strenum_657.py`
- `tests/unit/melder/test_cleaned_strenum_657.py`
- `tests/integration/melder/crystallizer/test_system_state_strenum_657.py`
- `tests/integration/melder/spellbook/test_socket_cache_strenum_657.py`
- `tests/unit/melder/spellbook/spell_crafter/validation/strategies/test_hidden_provider_strategy.py`
- `tests/unit/melder/spellbook/spell_crafter/validation/test_hidden_provider_report.py`
- `tests/unit/melder/spellbook/spell_crafter/system/validation/test_empty_collection_strategy.py`
- `tests/unit/melder/utilities/custom_exceptions/test_unresolved_input_error.py`
- `tests/component/melder/aether/conduit/test_conduit_component_waiting_consumer_wakes_for_its_provider.py`
- `tests/integration/melder/aether/conduit/test_one_active_spell_per_address_integration.py`
- `tests/integration/melder/crystallizer/test_graft_refuses_an_address_the_host_frame_serves_integration.py`
- `tests/integration/melder/spellbook/test_class_lookup_hidden_by_a_frame_is_refused_integration.py`
- `tests/integration/melder/spellbook/test_spellmap_consumer_waits_for_its_provider_integration.py`
- `tests/component/melder/aether/aetheric_mediator/test_aetheric_mediator_component.py`
- `tests/component/melder/aether/aetheric_mediator/test_aetheric_mediator_concurrency_component.py`
- `tests/component/melder/aether/conduit/test_conduit_component_policy_reader.py`
- `tests/component/melder/aether/dev_ops/change_control_manager/test_transaction_surface_component.py`
- `tests/integration/melder/aether/test_aether_integration_change_control_transactions.py`
- `tests/integration/melder/crystallizer/test_crystallizer_lifecycle_integration.py`
- `tests/unit/melder/crystallizer/test_crystallizer_gates.py`
- `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_request/transaction_request.py`
  (`ChangeTransactionType`)
- `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py`
  (a request keeps the transaction type it is given; the strategy lookup normalizes a name of its own)
- the two FrameLink unit files below read whole and run with the GIL off (41 passed); `FrameLinkContract.cleanup`,
  its four lock-guarded reads and `FrameLink.cleanup` read in src; the `CleanupRecheckHandshake(` call sites of
  the suite counted (34 in 31 files) (2026-11-08, GitHub #271)
- `tests/unit/melder/aether/test_frame_link_contract_profiles.py`
- `tests/unit/melder/aether/test_frame_link_runtime_contracts.py`
- `src/melder/nexus/rift/frame_link/frame_link_contract.py`
- `src/melder/nexus/rift/frame_link/frame_link.py`
- after the owner's decision that FrameLink's cleanup deletes `_lock` again: the FrameLink runtime file re-read
  whole, `FrameLink.cleanup` re-read in src, both FrameLink files run with the GIL off (40 passed) (2026-11-08)
- the Rift race module below read whole and run with the GIL off (4 passed); `Rift.create_frame_link`,
  `Rift.refresh_runtime_projections`, `Rift._apply_projection_sets`, `Rift.cleanup`, `Nexus.remove_rift`,
  `Nexus._reserve_target_frame` and `Nexus._release_target_frame` read in src; the component tiers recounted from
  disk (2026-11-08, GitHub #274, 0.2.8289)
- `tests/component/melder/aether/test_rift_component_concurrent_attach_and_refresh.py`
- `src/melder/nexus/rift/rift.py`
- `src/melder/nexus/nexus.py`
- the Rift agents-and-teardown module below read whole and the changed test of the Nexus orchestration file read,
  neither run by this pass; `Workstation.call_target` and `cleanup_target`, the three target commands of
  `CommandSystem`, `CodegenCommandSystem.execute_codegen`, `RiftSpace.cleanup`, `Rift.cleanup` with its marks and
  `_clean_owned_state`, and `Nexus.remove_rift` read in src; the three tiers recounted from disk (2026-11-08,
  GitHub #274, 0.2.8290-0.2.8292)
- `tests/component/melder/aether/test_rift_component_agents_and_teardown_do_not_deadlock.py`
- `tests/unit/melder/aether/test_nexus_orchestration_and_lifecycle.py`
- `src/melder/nexus/rift/rift_space/workstation.py`
- `src/melder/nexus/rift/rift_space/rift_space.py`
- `src/melder/nexus/rift/command_system/command_system.py`
- `src/melder/nexus/rift/command_system/codegen_command_system.py`
- the two Rift gate modules' docstrings, bounds and helpers read and their tests collected, the diffs of the
  agents-and-teardown module, `test_rift_gate.py`, the Nexus orchestration file and the four Rift doubles read,
  and the gate, its doors, `Nexus.remove_rift` and `Nexus.cleanup` read in src; the twelve Rift gate and room
  modules run with the GIL off (275 passed); the three tiers recounted from disk (2026-11-09, GitHub #274 step 3,
  0.2.8301)
- `tests/component/melder/aether/test_rift_component_gate_drains_before_teardown.py`
- `tests/unit/melder/aether/test_rift_gate_thread_tickets.py`
- `tests/unit/melder/aether/test_rift_gate.py`
- `tests/_nexus_viewer_matrix_support.py`
- `src/melder/nexus/rift/rift_gate/rift_gate.py`
- `src/melder/nexus/rift/frame_viewer/frame_viewer.py`
- The late bind compiled after its commit (0.2.8328, #362; the undone refused late bind of 0.2.8316, #330, before):
  - `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_late_bind_marks.py`
  - `tests/unit/melder/aether/dev_ops/change_control_manager/test_change_control_manager_bind_commit_compiles_nothing.py`
  - `tests/unit/melder/aether/dev_ops/risk_manager/test_risk_manager_refresh_spellbook_flag.py`
  - `tests/component/melder/spellbook/test_spellbook_component_failed_late_bind_stays_bound.py`
  - `tests/component/melder/aether/conduit/test_conduit_component_meld_refuses_open_late_bind.py`
  - `src/melder/aether/spellbook/spellbook.py`
  - `src/melder/aether/conduit/meld/meld.py`
  - `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py`
- The elastic retention settings and three small fixes (0.2.8319-0.2.8322, #354, #355, #353, #351): the eight new
  modules read whole and the diffs of the thirteen adapted ones and of the two #353 edits read; the source each
  pins read in the commits; no test run by this documentation pass; the unit and component tiers recounted from
  disk (2026-12-06):
  - `tests/component/melder/aether/conduit/test_conduit_component_hard_retired_lesser_leaves_id_lookup.py`
  - `tests/unit/melder/utilities/helpers/test_ulid_factory.py`
  - `tests/unit/melder/aether/conduit/creations/test_managed_spell_quantity_elastic_retention.py`
  - `tests/unit/melder/spellbook/bind/test_bind_elastic_retention_options.py`
  - `tests/unit/melder/spellbook/test_spell_elastic_retention_options.py`
  - `tests/unit/melder/spellbook/test_scan_bind_elastic_retention_options.py`
  - `tests/unit/melder/spellbook/test_spellbinder_elastic_retention_options.py`
  - `tests/component/melder/aether/conduit/test_conduit_component_managed_elastic_retention.py`
  - `tests/integration/melder/crystallizer/test_managed_spell_options_record_integration.py`
  - `tests/unit/melder/crystallizer/test_spell_crystal_managed_options.py`
  - `tests/unit/melder/spellbook/bind/test_binding_manifest.py`
  - `tests/unit/melder/build_assets/test_agent_metadata_builder.py`
  - `src/melder/aether/conduit/conduit_ward/conduit_ward.py`
  - `src/melder/utilities/helpers/ulid_factory.py`
  - `src/melder/aether/spellbook/bind/bind.py`
  - `src/melder/aether/conduit/creations/managed_spell_quantity.py`
  - `src/melder/crystallizer/crystals/spell_crystal.py`
- `new_ulid()`'s per-thread minting (0.2.8326, #360): `test_ulid_factory.py` rewritten and read whole, and the source
  it pins read in the change; run by this pass with the GIL off (12 passed, the fork test skipped on Windows):
  - `tests/unit/melder/utilities/helpers/test_ulid_factory.py`
  - `src/melder/utilities/helpers/ulid_factory.py`
- A root's teardown and its creation gates (0.2.8331, C10 of GitHub #209): the new file read whole and the
  diffs of the three adapted ones read; the source each pins read in the working tree; the four files run with the
  GIL off, 281 passed (2026-12-12):
  - `tests/component/melder/aether/conduit/test_conduit_component_root_teardown_gates.py`
  - `tests/unit/melder/utilities/synchronization/test_creation_gate.py`
  - `tests/unit/melder/utilities/synchronization/test_creation_gate_controller.py`
  - `tests/unit/melder/spellbook/test_spellbook.py`
  - `src/melder/aether/conduit/conduit.py`
  - `src/melder/aether/spellbook/spellbook.py`
  - `src/melder/utilities/synchronization/creation_gate.py`
  - `src/melder/utilities/synchronization/creation_gate_controller.py`
- A failed transfer's rollback reports what it could not undo, and `cleanup_spell` takes a spell_id (0.2.8332, C11
  of GitHub #209): the two new files read whole and the diffs of the two adapted ones read; the source each pins
  read in the working tree; no test run by this documentation pass (2026-12-13):
  - `tests/component/melder/aether/conduit/test_conduit_component_failed_transfer_rollback_reports.py`
  - `tests/component/melder/aether/conduit/test_conduit_component_cleanup_spell_by_spell_id.py`
  - `tests/unit/melder/aether/conduit/conduit_ward/transfer/test_transfer_of_ownership.py`
  - `tests/unit/melder/aether/conduit/conduit_ward/transfer/test_transfer_of_ownership_contracts.py`
  - `src/melder/aether/conduit/conduit_ward/transfer/transfer_of_ownership.py`
  - `src/melder/aether/conduit/conduit.py`
- A borrower follows its lender's notch to a version staged after conjure and never melded (0.2.8333, C9 of
  GitHub #209): the new file read whole; the source it pins read in the working tree; no test run by this
  documentation pass (2026-12-13):
  - `tests/component/melder/aether/conduit/test_conduit_component_borrower_melds_lender_notched_version.py`
  - `src/melder/aether/spellbook/spellbook.py`
  - `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py`
  - `src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py`
  - `src/melder/aether/conduit/conduit.py`
  - `src/melder/aether/conduit/conduit_ward/conduit_ward.py`
- A notch whose version fails its structural check stands, active and broken; every notch checks its version fresh
  unless `notch_spell(validate=False)`, and a notch's commit compiles nothing (0.2.8334, C15 of GitHub #209): the new
  file, the rewritten integration file and three unit files read whole (the third, the bind-commit file, is listed
  under the late bind above), and the diff of `test_change_control_manager.py` read; the source each pins
  read in the working tree; no test run by this documentation pass (2026-12-14):
  - `tests/integration/melder/aether/conduit/test_notch_refused_at_commit_integration.py`
  - `tests/component/melder/aether/conduit/test_conduit_component_notch_check_holds_other_melds.py`
  - `tests/unit/melder/aether/conduit/test_conduit_notch_target.py`
  - `tests/unit/melder/aether/dev_ops/change_control_manager/test_devops_transaction_type_strenum_657.py`
  - `src/melder/aether/spellbook/spellbook.py`
  - `src/melder/aether/conduit/conduit.py`
  - `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py`
  - `src/melder/utilities/custom_exceptions/spellbook_validation_error.py`
- Incidents, owed checks and change records; one record per bind window (0.2.8335, GitHub #372; C16 of #209): the
  twenty-three new files' test names, docstrings and line counts read, the change records' integration test and the
  meld producers' and validate-pending tests read further, and the diff of every changed test file's test names read
  against HEAD; the source each pins read in the working tree; no test run by this documentation pass (2026-12-15):
  - the new files, listed under their clusters' Key Files (C1) and in the code map
  - `tests/unit/melder/aether/dev_ops/risk_manager/test_risk_manager_refresh_spellbook_flag.py`,
    `tests/unit/melder/aether/dev_ops/risk_manager/test_risk_manager.py`,
    `tests/unit/melder/aether/dev_ops/spell_system_states/test_conduit_resolution_state.py`,
    `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_state.py`,
    `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_non_resolvable.py`,
    `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_verdict_retirement.py`,
    `tests/unit/melder/aether/dev_ops/incident_manager/test_incident.py`,
    `tests/unit/melder/aether/dev_ops/test_dev_ops_manager.py`,
    `tests/unit/melder/aether/conduit/test_conduit_notch_target.py`,
    `tests/unit/melder/aether/conduit/conduit_ward/transfer/test_transfer_of_ownership.py`,
    `tests/unit/melder/spellbook/spell_crafter/system/test_spell_system_validation_system.py` and
    `tests/unit/melder/spellbook/test_spellbook.py` (the test-name diffs)
  - `src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py`
  - `src/melder/aether/aetheric_frame/dev_ops/incident_manager/incident_manager.py`
  - `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py`
  - `src/melder/aether/spellbook/bind_window.py`
  - `src/melder/aether/conduit/meld/meld.py`
- Every first frame seals the spell-id regime, and a borrowed copy made active again announces its keys (0.2.8336,
  C13 and C14 of GitHub #209): the new file and the six new tests of the three changed files read whole, the source
  each pins read in the working tree; the tests were run in the change's own pass, the GIL off (2026-12-16):
  - `tests/component/melder/aether/conduit/test_conduit_component_reactivated_grant_wakes_refused_consumer.py`
  - `tests/component/melder/aether/test_aether_component_configuration_collapse_on_first_frame.py`
  - `tests/unit/melder/aether/test_aether.py`
  - `tests/unit/melder/spellbook/test_spellbook.py`
  - `src/melder/aether/aether.py`
  - `src/melder/aether/spellbook/spellbook.py`
- The dirty-index set removed, C7's docstring corrected (0.2.8337, C4 and C7 of GitHub #209): the diff of the eight
  changed files read whole, the source they pin read in the working tree; the eight files and the DevOps test
  trees were run, the GIL off (2026-12-16):
  - `tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states.py`
  - `tests/component/melder/aether/dev_ops/spell_system_states/test_spell_system_states_component.py`
  - `tests/integration/melder/spellbook/test_spellbook_integration_post_conjure_bind_snapshot.py`
  - `src/melder/aether/aetheric_frame/dev_ops/spell_system_states/spell_system_states.py`
- The DevOps room commands; the conduit's incident read and owed check made private (0.2.8338, GitHub #380): the
  three new files read whole, the diff of the thirteen changed files read against HEAD and their tests counted from
  the syntax tree, the source each pins read in the working tree; no test was run by this documentation pass
  (2026-12-17):
  - `tests/unit/melder/aether/test_rift_devops_system.py`
  - `tests/unit/melder/aether/test_command_system_devops_commands.py`
  - `tests/component/melder/aether/test_rift_devops_commands_component.py`
  - the changed files, listed under their clusters and in the code map, and
    `tests/integration/melder/aether/conduit/test_annotation_category_collision_integration.py`
  - `src/melder/nexus/rift/rift_space/devops_system/rift_devops_system.py`
  - `src/melder/nexus/rift/command_system/command_system.py`
  - `src/melder/nexus/rift/rift_space/capability_rift_space.py`
  - `src/melder/nexus/rift/rift_space/codegen_rift_space.py`
  - `src/melder/aether/conduit/conduit.py`
- The capability room serves both DevOps commands (0.2.8339, GitHub #380): the diff of the four changed test files
  read against HEAD, the changed tests read whole and every test counted from the syntax tree (HEAD's counts
  reproduced first), and the room lists and owed-check summaries they pin read in the working tree; no test was run
  by this documentation pass (2026-12-17):
  - `tests/unit/melder/aether/test_command_system_devops_commands.py`
  - `tests/component/melder/aether/test_rift_devops_commands_component.py`
  - `tests/unit/melder/aether/conduit/test_conduit_validate_pending.py` and
    `tests/component/melder/aether/conduit/test_conduit_component_validate_pending.py` (module docstrings only)
  - `src/melder/nexus/rift/command_system/command_system.py`
  - `src/melder/nexus/rift/command_system/capability_command_system.py`
  - `src/melder/aether/spellbook/spellbook.py`
- A crystallizer load holds the Aetheric Mediator plane and frame births wait for it (0.2.8340, C17 of GitHub
  #209): the two new files read whole, the three tests `test_load_gate.py` gained read against 0.2.8339, every test
  counted from the files, the tier counts recounted from disk, and the source each pins read in the working tree;
  no test was run by this documentation pass (2026-12-19):
  - `tests/unit/melder/utilities/synchronization/test_load_gate.py`
  - `tests/component/melder/aether/test_aether_component_frame_doors_plane_claims.py`
  - `tests/integration/melder/crystallizer/test_load_plane_claims_integration.py`
  - `src/melder/utilities/synchronization/load_gate.py`
  - `src/melder/aether/aether.py`
  - `src/melder/crystallizer/crystal_loader_system/crystal_loader_system.py`
  - `src/melder/crystallizer/crystal_loader_system/restore_engine.py`
- Nested transactions on the Aetheric Mediator plane (0.2.8341, GitHub #382): the two new files read whole, the two
  tests the frame-doors module gained read against 0.2.8340 (`git diff` of the landing), every test counted from the
  files, the tier counts recounted from disk, and the source each pins read in the working tree; no test was run by
  this documentation pass (2026-12-19). Re-read on 2026-12-20 after the landing's follow-up: the nested module's ninth
  test (the depth restore on a raising extension) and the frame-doors module's docstring, both against the working
  tree; the tier counts are unchanged (no module added); no test was run:
  - `tests/unit/melder/aether/aetheric_mediator/test_claim_table_extend_unit.py`
  - `tests/component/melder/aether/aetheric_mediator/test_aetheric_mediator_nested_transactions_component.py`
  - `tests/component/melder/aether/test_aether_component_frame_doors_plane_claims.py`
  - `src/melder/aether/aetheric_mediator/mediator.py`
  - `src/melder/aether/aetheric_mediator/nested_transaction_joiner.py`
  - `src/melder/aether/aetheric_mediator/admission_orchestrator.py`
  - `src/melder/aether/aetheric_mediator/claim_table.py`
  - `src/melder/aether/aether.py`

- Cleaning up one spell leaves the others working, and a whole-Book run ends its own results (0.2.8346, GitHub #384):
  the three new files read whole, the diff of the twenty changed ones read against HEAD, the source each pins read in
  the working tree; the changed trees were run in the change's own pass, the GIL off (2026-12-22):
  - `tests/component/melder/aether/conduit/test_conduit_component_cleanup_spell_leaves_other_spells_working.py`
  - `tests/component/melder/spellbook/test_spellbook_component_resolution_run_ends_its_results.py`
  - `tests/unit/melder/spellbook/spell_crafter/system/test_resolution_run_artifacts.py`
  - `tests/component/melder/spellbook/compiler_test_helpers.py`
  - `tests/unit/melder/spellbook/test_spellbook_creation_system_resolution_fastpath.py`
  - `src/melder/aether/spellbook/spell_compiler/system/resolution_run_artifacts.py`
  - `src/melder/aether/spellbook/spell_compiler/phases/compiler_phase_5.py`
  - `src/melder/aether/spellbook/spell_compiler/spell_compiler_system.py`
  - `src/melder/aether/spellbook/spellbook_creation_system.py`

- A check of the whole Book goes through its spells' creation gates (0.2.8347, GitHub #392): the new file read whole,
  the diffs of the three changed ones read against HEAD, the source each pins read in the working tree; the changed
  trees were run in the change's own pass, and the new file on 0.2.8346's source too (2026-12-22):
  - `tests/component/melder/aether/conduit/test_conduit_component_check_goes_through_the_gates.py`
  - `tests/unit/melder/aether/conduit/meld/creation_context/test_creation_context_rebuild.py`
  - `tests/unit/melder/aether/conduit/test_conduit_resolution_validation.py`
  - `tests/unit/melder/aether/conduit/test_conduit_validate_resolution_incidents.py`
  - `src/melder/aether/conduit/conduit.py`
  - `src/melder/aether/conduit/meld/creation_context/creation_context_rebuild.py`

## Open Questions
- ANSWERED 2026-09-26 (was: whether future external CI/docs should describe a
  formal marker taxonomy or shard map; no in-repo CI workflow evidence existed).
  CI is in the repository and runs no shards; tiers are selected by directory,
  not by the declared `integration` and `component` markers.
- Whether the tracked generated packages under tests/experimentation/ and the six
  `bundle.json` leftovers should leave the repository (see `## Unknowns`).
- Whether the mocks directory needs its own canonical component doc later as
  scan/bind coverage grows.

## Context / Handoff Summary
2026-12-22 a check of the whole Book goes through its spells' creation gates (0.2.8347, GitHub #392, a story under
#209; patch check_goes_through_the_creation_gate_2026_12_22): one new module in the Aether component cluster,
`test_conduit_component_check_goes_through_the_gates.py` (11 tests), and changes in three unit modules. The rebuild
window's tests gain six (its deadline, its two errors, a spell or a gate that ends while it opens), and its failed-drain
test reads the gate's own error as the cause. The three unit tests that had an automatic conduit's check run its phases
now pin that it runs none; the dynamic conduit's tests pin the runs behind closed gates. The component tier, its aether
tree and the three-tier total are recounted from disk (210 among 212, 107 and 994). Where to start: the #392 entries of
the Aether component cluster and of the conduit's unit tests.

2026-12-22 cleaning up one spell leaves the others working (0.2.8346, GitHub #384, a story under #209; patch
resolution_run_owns_its_results_2026_12_22): three new modules, two of them written failing first. In the Aether
component cluster, `test_conduit_component_cleanup_spell_leaves_other_spells_working.py` (3 tests, 5 cases) pins what
the other spells do after a cleanup; in the Spellbook Compiler Component Cluster,
`test_spellbook_component_resolution_run_ends_its_results.py` (2 tests) pins what a run cleans when it ends; and in the
Spellbook Compiler Unit Cluster, `test_resolution_run_artifacts.py` (5 tests) pins the holder itself. The tests that
read a whole-Book run's index and root map from the spell it was started with read them from the run now, through the
`whole_book_run` helper of `compiler_test_helpers.py` or a holder of their own, and the two scope tests of
`test_spellbook_creation_system_resolution_fastpath.py` pin the scope read from the target's own blueprint. The unit and
component tiers, the component aether and spellbook trees and the three-tier total are recounted from disk (590 among
593, 209 among 211, 106, 91 and 993). Where to start: the #384 entries of those three clusters.

2026-12-19 the Aetheric Mediator plane nests transactions (0.2.8341, GitHub #382, a story under #209; patch
aetheric_mediator_nested_transactions_2026_12_19): two new files and one changed. In the Aetheric Mediator Lifecycle
Unit Cluster, `test_claim_table_extend_unit.py` (6 tests) pins `ClaimTable.try_extend` on a bare table - covered
scopes skipped, free ones granted, another holder's claim and an upgrade refused, all or nothing; in the Aether
component cluster, `test_aetheric_mediator_nested_transactions_component.py` (9 tests) drives a real plane with two
test-only strategies through the nesting rules, `get_active_session()` and the depth put back when an extension
raises, and
`test_aether_component_frame_doors_plane_claims.py` gains two tests (9; it held 7): a birth on the thread holding the
`world` claim nests under that session, and a refused birth still cleans its frame-creation identity. The code map
adds two records and remeasures one (304 lines; it read 256). The unit and component tiers, their aether trees and
the three-tier total are recounted from disk (583 among 586, 206 among 208, 248 and 105, and 983). No test was run
by this documentation pass. Where to start: the #382 entries of the Aetheric Mediator Lifecycle Unit Cluster and
the Aether component cluster.

2026-12-20 `test_aether.py` loses three tests (0.2.8342, GitHub #209; patch aether_always_present_fields_2026_12_20):
the two that set `_aetheric_frames = None` before `_ensure_frame` or inside its lock and expected "Aether frame
registry is unavailable.", and the one that expected `_detach_cleaned_frame` to no-op on a None registry. No live
Aether holds a None registry - `__init__` builds it and `cleanup` deletes it last - and the guards those tests
pinned are gone; the module holds 139 tests (it held 142). No module was added or removed, so no tier count moves.

2026-12-20 the weak containers report their callbacks' failures (0.2.8345, GitHub #209; patch
weak_callback_errors_and_topology_reads_2026_12_20): five new unit modules, written failing first. In the
Utilities Unit Cluster, `test_weak_ref_node_callback_errors.py` (3 tests) pins both firing paths raising one
ExceptionGroup after every callback ran, and the dict, list and set modules (10, 11 and 12 tests) pin each firing
method finishing its work before it raises, the auto-pruning list and set removing each element once, and a dict
prune reading no whole map. In the DevOps Control Plane Unit Cluster, `test_spell_system_states_public_reads.py` (4
tests) pins the registry's two public reads. Three unit modules - `test_spell_system_adjacency_builder.py`,
`test_spell_occurrence_analyzer_strategy.py` and `test_socket_kind_strenum_657.py` - give their registry
stand-ins the two public reads, since their set-up mirrored the private fields the builder and the analyzer
read until then. The unit tier, its aether tree and the three-tier total are recounted from disk (589 among 592,
250, and 990).

2026-12-20 the Book reaches its RiskManager directly (0.2.8344, GitHub #209; patch
risk_manager_lookup_and_dead_guards_2026_12_20): one new module and two changed. In the Spellbook Runtime And
Binding Component Cluster, `test_spellbook_component_risk_manager_errors_surface.py` (1 test) pins a late bind
raising its RiskManager's registration error with the spell bound. In the Unit Cluster, `test_spellbook.py`'s
`test_risk_manager_helpers_reach_the_frames_manager_and_let_its_errors_through` replaces the test that pinned the
swallowing, and three conjure tests holding dummy spells stub the conduit's registration, which their RiskManager
cannot seed. `test_weak_concurrent_dict.py` gains two tests for `clear()` and `batch_update()` on an auto-pruning
dict, written failing first. The component tier and the three-tier total are recounted from disk (207 among 209,
and 985).

2026-12-20 the lineage registry swallows no error (0.2.8343, GitHub #209; patch
side_findings_swallow_and_prune_2026_12_20): one new module and two changed. In the DevOps Control Plane Unit
Cluster, `test_spell_system_states_errors_surface.py` (3 tests) pins `cleanup`, `set_risk_manager` and
`drop_conduit_resolution_state` raising a child's error, and `test_spell_system_states.py`'s
`test_cleanup_raises_a_childs_failing_cleanup` replaces `test_cleanup_tolerates_child_cleanup_failures`, which
pinned the swallowing. `test_weak_concurrent_dict.py` gains `test_prune_survives_an_entry_removed_while_it_iterates`
(deterministic, written failing first), and `test_concurrent_auto_prune_heavy` now asserts its threads finished
without an error instead of letting a thread's death pass as a warning. The unit tier, its aether tree and the
three-tier total are recounted from disk (584 among 587, 249, and 984).

2026-12-19 a crystallizer load holds the Aetheric Mediator plane and frame births wait for it (0.2.8340, C17 of GitHub
#209; patch plane_load_claims_2026_12_17): two new files. In the Aether component cluster,
`test_aether_component_frame_doors_plane_claims.py` (7 tests) holds `world` through the plane as a checkpoint load
does and drives Aether's two frame doors and the load's admitted threads against it; in the crystallizer
integration cluster, `test_load_plane_claims_integration.py` (9 tests) pauses real checkpoint and formation loads
after load authority and acts on other threads - the claims each load holds, the births that wait, the regime and
same-name races of #209 closed, the unapplied posture reported, a failed load's claim released, a nested load
refused. In the utilities unit cluster `test_load_gate.py` gains three `admits_calling_thread` tests (27; it held
24). The 19 new tests were written first: on 0.2.8339, 17 failed for their expected reasons (#209 note 7873057813).
The code map adds two records and remeasures one (711 lines; it read 630). The component and integration tiers, the
component aether tree and the three-tier total are recounted from disk (205 among 207, 194 among 201, 104 and 981;
the integration tier also counts 0.2.8335's change-records module for the first time). No test was run by this
documentation pass. Where to start: the C17 entries of the Aether component and crystallizer integration clusters.

2026-12-17 the capability room serves both DevOps commands (0.2.8339, GitHub #380; the owner's decision of 2026-12-17):
no file is added or removed; four change. In the Aether/Nexus/Rift unit cluster,
`test_command_system_devops_commands.py` keeps 15 tests and runs 30 cases (27 at 0.2.8338): the capability room's list,
catalog rows and tool schemas expect both commands; the refusal of an unlisted command runs for the static room's two
only; the ACL and closed-frame refusals run for both commands in both rooms, and the `devops_validate_pending` result
and lock-release tests in both rooms; and `test_a_capability_room_dispatches_both_devops_commands_through_run_command`
(which was `test_a_capability_room_dispatches_its_devops_read_through_run_command`) runs both commands. In the Aether
component cluster, `test_rift_devops_commands_component.py` keeps 5 tests and 8 cases: the notch's summary it quotes
ends "... in a Nexus capability or codegen room runs.", and
`test_a_capability_room_lists_runs_and_settles_a_notchs_owed_check` (which was
`test_a_capability_room_lists_incidents_and_refuses_to_run_owed_checks`) settles a notch's owed check in a capability
room. `test_conduit_validate_pending.py` and `test_conduit_component_validate_pending.py` change their module docstrings
only. The code map remeasures the four (906 and 420 lines; they read 892 and 428; the other two unchanged at 290 and
432). The tier counts are unchanged. Where to start: the DevOps entries of the Aether/Nexus/Rift unit cluster.

2026-12-17 the DevOps room commands; the conduit's incident read and owed check made private (0.2.8338, GitHub #380;
patch devops_room_commands_2026_12_17): three new files. In the Aether/Nexus/Rift unit cluster,
`test_rift_devops_system.py` (13 tests, 37 cases) pins `RiftDevOpsSystem` - its ids, the argument refusals moved
from the conduit's tests with the commands' wording, the member and spell-id pass-through and cleanup - and
`test_command_system_devops_commands.py` (15 tests, 27 cases) pins the room commands on the three real command
systems over doubles: each room's list, the catalog rows and tool schemas, the refusals, the results, the command
lock released during a check, and Conduit's lost attributes. In the Aether component cluster,
`test_rift_devops_commands_component.py` (5 tests, 8 cases) drives a notch's owed check through real Nexus rooms.
Changed, thirteen files: the conduit's incident tests call the private `_list_incidents(status)` and
`_validate_pending(spell_ids)` - `test_conduit_list_incidents.py` keeps 5 tests (it read 7) and
`test_conduit_validate_pending.py` 9 (it read 10), their refusal tests moved - as do five Aether component files and
the change-records integration file; the tests that quote the meld gate's incident line or the batch error's first
line expect the new wording (`test_meld_incident_producers.py`, two of those component files, and three integration
files, one of them `test_annotation_category_collision_integration.py`, a file this map does not list); and
`test_nexus.py`'s codegen list pin expects the two DevOps commands. The code map adds three records and remeasures
twelve; the unit and component tier counts and their aether trees are recounted. Where to start: the DevOps entries
of the Aether/Nexus/Rift unit cluster.

2026-12-16 the dirty-index set is removed and C7's docstring corrected (0.2.8337, C4 and C7 of GitHub #209; patch
dirty_index_set_removal_2026_12_16): the 53 reads of `consume_dirty_indexes()` in eight files - the DevOps Control
Plane unit and component clusters, the Spellbook runtime and binding component cluster, and the Aether and
Spellbook integration clusters - now assert the marks themselves: the lineage's validity, change reason and flags
after the action, each lineage first returned to its compiled state with `clear_dirty` where the drain used to
clear earlier marks, or the set a mark returns. Three tests are renamed for what they now prove:
`test_walk_gates_every_lineage_it_marks_and_never_the_seed`,
`test_component_spell_system_states_registration_leaves_each_lineage_gated` and
`test_aether_spell_system_states_registration_leaves_each_lineage_gated`. The code map remeasures three records
(389, 274 and 498 lines; they read 388, 272 and 497). Where to start: the DevOps Control Plane unit cluster.

2026-12-16 every first frame seals the spell-id regime, and a borrowed copy made active again announces its keys
(0.2.8336, C13 and C14 of GitHub #209; patch first_frame_seal_and_copy_reactivation_2026_12_16): one new file in the
Aether component cluster, `test_conduit_component_reactivated_grant_wakes_refused_consumer.py` (1 test: a borrower's
consumer refused while its granted copy was parked builds it again after the lender's notch back); in the same
cluster `test_aether_component_configuration_collapse_on_first_frame.py` gains its Nexus case (a first frame Nexus
creates seals the caller's per-frame regime) and joins the cluster's Key Files; `test_aether.py` (142) in the
Aether/Nexus/Rift unit cluster gains three `_create_frame` seal tests and `test_spellbook.py` (147) in the Spellbook
runtime and binding unit cluster two reactivation tests. Five of the seven new tests were written failing first; the
other two are guards. The code map adds one record and remeasures one (5849 lines; it read 5801). Where to start:
the C13 and C14 entries of the Aether component cluster.

2026-12-15 incidents, owed checks and change records; one record per bind window (0.2.8335, GitHub #372; C16 of
#209; patch incidents_and_change_records_2026_12_15): twenty-three new files, mapped under the clusters their areas
belong to - the DevOps Control Plane unit cluster (the RiskManager's reasons, the registry's read-only reads, the
incident lifecycle, root cause and record, the change-record queue and the mediator's writer), the Spellbook runtime
and binding unit cluster (`BindWindow`, the conduit's new verbs over stubs, the meld's producers), the Aether
component cluster (incidents, `validate_pending`, the untyped bind end and the flag's reasons in a real frame), the
Spellbook runtime and binding component cluster (one record per window - the C16 interleavings - and the late bind's
and the notch's incidents) and the Aether integration cluster (a real frame's change records). Changed files: the
tests that pinned a swallowed callback, seeding or recorder error now pin its propagation; the window-end refresh's
tests close a window's reason; `test_conduit_notch_target.py` (21), `test_incident.py` (30), `test_dev_ops_manager.py`
(61), `test_spellbook.py` (145) and `test_transfer_of_ownership.py` (132) gain tests. The code map adds twenty-three
records and remeasures thirteen. Where to start: the DevOps Control Plane unit cluster.

2026-12-14 a notch whose version fails its structural check stands, active and broken; every notch checks its
version fresh unless `notch_spell(validate=False)`, and a notch's commit compiles nothing (0.2.8334, C15 of GitHub
#209; patch notch_commits_then_checks_2026_12_13): one new file in the Aether component cluster,
`test_conduit_component_notch_check_holds_other_melds.py` (2 tests: a meld issued during the notch's held-open check
waits, then builds a sound version or raises a broken one's report); `test_notch_refused_at_commit_integration.py`
in the Spellbook integration cluster is rewritten to the new contract under its old name (18 tests, 14 of them
failing first); `test_conduit_notch_target.py` in the Spellbook runtime and binding unit cluster gains three tests
(19: `validate` passed on, a non-bool refused, the error the Book returns raised after the commit) while its stub
Book returns no check error; and the DevOps Control Plane unit cluster's
`test_change_control_manager_bind_commit_compiles_nothing.py` and the string-enum component's
`test_devops_transaction_type_strenum_657.py` pin a notch commit that compiles nothing. The code map adds one record
and remeasures four (725, 318, 202 and 225 lines; they read 626, 263, 197 and 214).
`test_change_control_manager.py`, whose structural-validator test now pins that a notch commit compiles nothing, is
a file this map does not list. Where to start: the notch entry of the Spellbook integration cluster.

2026-12-13 a borrower follows its lender's notch to a version the lender staged after conjure and never melded
(0.2.8333, C9 of GitHub #209; patch borrower_reactivation_risk_2026_12_13): one new file in the Aether component
cluster, `test_conduit_component_borrower_melds_lender_notched_version.py` (3 tests, 6 cases; the five borrower
cases written failing first on 0.2.8332). The meld-by-index file's borrower test still melds through the lender
first, as it was written around C9; only its docstring changed, to say C9 no longer applies. Where to start: the
borrower entry of the Aether component cluster.

2026-12-13 a failed transfer's rollback reports what it could not undo, and `cleanup_spell` takes a spell_id
(0.2.8332, C11 of GitHub #209; patch transfer_rollback_reports_2026_12_12): two new files in the Aether component
cluster, `test_conduit_component_failed_transfer_rollback_reports.py` (6 tests) and
`test_conduit_component_cleanup_spell_by_spell_id.py` (7 tests, 8 cases). `test_transfer_of_ownership.py` gains 8
tests - `_rollback`'s report of each failing step, the restore helpers raising what they could not restore (the
creations undo after restoring the source), the disable undo on a live and a retired state, and the notes a failed
transfer's error carries for a failing undo step, a log line it could not write and an incident it could not
record - and rewrites the 2 that pinned the swallowing (a missing cluster, a primary ward's error); its stand-ins
gain a `FakeLogger` on each conduit and `cleaned` on the lineage state, as do those of
`test_transfer_of_ownership_contracts.py`. Both unit files are files this map keeps below cluster level. Where to
start: the failed-transfer entry of the Aether component cluster.

2026-12-12 a root's teardown closes and drains its creation gates and ends its indexes' gates (0.2.8331, C10 of
GitHub #209; patch root_teardown_index_gates_2026_12_12): one new file, `test_conduit_component_root_teardown_gates.py`
(7 tests) in the Aether component cluster; `test_creation_gate.py` gains 2 tests and `test_creation_gate_controller.py`
3 tests and a cleaned-guard case; `test_spellbook.py`'s link-contract test gives its stand-in conduit the gate
controller the Book's teardown now reads. The new file's borrower case came after the change, on the owner's
call. Where to start: the root-teardown entry of the Aether component cluster.

2026-12-10 the late bind compiles after its commit (0.2.8328, #362):
`test_spellbook_component_failed_late_bind_stays_bound.py` and
`test_change_control_manager_bind_commit_compiles_nothing.py` replace the three files that pinned the undo
(`test_spellbook_component_failed_late_bind_is_undone.py`, `test_change_control_manager_refused_bind_unwind.py`,
`test_creations_forget_slot.py`), and 58 tests in seven files that pinned the undo or the bind commit's compile now
pin a failed late bind that stays bound and broken. Where to start: the late-bind entries of the Spellbook and
change-control clusters.

2026-12-09 one registry decides which Book owns a spell_id (0.2.8327; GitHub #361; patch spell_id_registry_2026_12_09):
two new files - `test_spellbook_component_spell_id_registry.py` (312 lines; 11 tests, 15 cases) in the Spellbook
Runtime And Binding Component Cluster and `test_spell_id_registry.py` (98 lines; 5 tests) in the Aether/Nexus/Rift
Unit Cluster - and two `extend_embargoes` tests in the DevOps Control Plane Unit Cluster. Tests that bound one object in
two Books of one scope bind distinct classes, or clean the first Book, on purpose; the regime file's strict xfail of
racing conjures is a passing test of racing binds; the integrity file is rewritten to bind-time refusals; the frame,
Aether and integration tests read the registry or `_check_for_spell`'s bool where they read the retired links, sweeps
and preflight; `test_aetheric_frame_cleanup_race.py` and `test_aether_component_frame_sweep_races.py`, which raced the
retired reads, are deleted. The code map adds five entries and remeasures two. Still unknown: see Unknowns. Where to
start: Subcomponent: Spellbook Runtime And Binding Component Cluster.

2026-12-09 `new_ulid()` mints from per-thread state (0.2.8326; GitHub #360; patch new_ulid_thread_minting_2026_12_09):
`test_ulid_factory.py` grows from 6 tests to 13 (327 lines) in the Utilities Unit Cluster - the reference tests now
pin 16 random bytes through a `pin` fixture that drops the thread's minting state, and the new ones cover the random
characters' evenness, one draw per 256 ids, a batch per thread, the reset seam, the fork guard (POSIX only), the clock
across milliseconds and a failed draw. Its coverage bullets, key-file line and core-map entry are rewritten; no
module joins or leaves, so the tier counts stand. Still unknown: the fork test has run only where `os.fork` exists,
not on the Windows machine this pass used. Where to start: `### Subcomponent: Utilities Unit Cluster`.

2026-12-06 bind or find in one step (0.2.8325; GitHub #358; patch ensure_bound_2026_12_06): three new modules join
their clusters' coverage lists, their file lists and the core map - `test_bind_spell_id_for.py` (70 lines; 2 tests, 4
cases) in the Spellbook Runtime And Binding Unit Cluster, `test_spellbook_component_ensure_bound.py` (380 lines; 13
tests, 19 cases) in the Spellbook Runtime And Binding Component Cluster and
`test_conduit_component_ensure_bound_facade.py` (114 lines; 5 tests) in the Aether Component Cluster, all written
failing first with the GIL off. The unit tier is recounted, 567 among 570, and the component tier, 189 among 191.

2026-12-06 a spell-ID collision has a type (0.2.8324; GitHub #356; patch spell_id_collision_error_2026_12_06): two new
modules join their clusters' coverage lists, their file lists and the core map - `test_spell_id_collision_error.py`
(71 lines; 5 tests) in the Utilities Unit Cluster and
`test_spellbook_component_spell_id_collision_and_registered_lookup.py` (208 lines; 9 tests, 10 cases) in the Spellbook
Runtime And Binding Component Cluster, both written failing first with the GIL off. The unit tier is recounted, 566
among 569, and the component tier, 187 among 189.

2026-12-06 Melder's annotations spell unions with Optional and Union (0.2.8323; GitHub #357; patch
union_annotation_sweep_2026_12_06): one new module joins the Repository Tooling Unit Cluster's coverage list, its file
list and the core map - `test_source_follows_the_code_rules.py` (239 lines; 7 tests), written failing first on the
unchanged tree with the GIL off (452 union annotations, 1 `type: ignore`, 4 future imports) - and the
repository-tooling count becomes 14. The unit tier is recounted from disk, 565 among 568; the integration tier,
flagged by the last pass, is recounted too, 192 among 199 (it read 189 among 196 from 2026-11-08). No other test
module changed: no test pinned the old spelling. Next to map: the three integration modules counted for the first time
here, and the fifteen modules the last pass counted first, against the catalogs.

2026-12-06 the elastic pool's retention as bind options and three small fixes (0.2.8319-0.2.8322; GitHub #354, #355,
#353 and #351; patch elastic_retention_and_small_fixes_2026_12_06): eight new modules join their clusters' coverage
lists, their file lists and the core map - the #354 component module (215 lines; 6 tests, 8 cases, written failing
first on 0.2.8318) and the #351 component module (271 lines; 6 tests) in the Aether Component Cluster;
`test_managed_spell_quantity_elastic_retention.py` (432 lines; 19 tests, 26 cases) in the Managed Spell Pools Unit
Cluster; the four elastic retention modules of Bind (78 cases), the Spell (14), `scan_bind` (12) and `SpellBinder`
(5) in the Spellbook Runtime And Binding Unit Cluster; and `test_ulid_factory.py` (137 lines; 6 tests) in the
Utilities Unit Cluster. The adapted modules keep their entries with their new coverage: the binding manifest's hash
of an unset setting (10 tests, 27 cases), the crystal's record 5.1.0 keys (11 tests), the elastic record through
restore and graft (6 tests), the stamp 5.1.0, the Conduit facade and the seven managed modules whose Spell doubles
carry the five settings as None, and the agent-metadata pin that `Package` left (renamed
`test_package_left_melder_by_owner_ruling`); the core map remeasures thirteen modules, and the record-version
module's note, which read "the stamp is 5.0.0", is corrected. Removed by #353 and catalogued nowhere here: the eight
`Pack`/`Package` modules of tests/unit/melder/utilities/helpers/ and the `Package.describe` regression of
`test_type_checking_annotation_introspection.py`. The unit and component tiers are recounted from disk - 564 among
567 and 186 among 188, eleven and four modules of the lanes between 0.2.8301 and this pass counted for the first
time - with each tree they hold; the integration tier, which this pass did not change, is not recounted (it reads
189 among 196 from 2026-11-08; 192 among 199 are on disk today). No test was run by this documentation pass. Next
to map: recount the integration tier, and check the fifteen modules first counted here against the catalogs -
which of them a cluster already names is not established by this pass.

2026-11-30 one route retires a spell (0.2.8318, GitHub #343, items C1-C3 of #209): one new component module,
`test_spellbook_component_spell_cleanup_route.py` (676 lines; 21 tests, 35 cases), joins the spellbook component
cluster's coverage list, its file list and the core map. The direct-cleanup refusal's integration suite keeps its
coverage entry with a note - a direct cleanup now refuses with `cleanup_spell`'s text, which the suite matches by the
part the texts share - and the core map remeasures it and the four other recorded modules this change edited
(`test_spell.py`, `test_spellbook_component_spellbook.py`, `test_spellbook_integration_spell_crafter.py`,
`test_spellbook_component_staged_version_keeps_active_signature.py`). The edited modules no catalog names stay
uncatalogued, and the tier counts and the core set's number, last recounted at 0.2.8301, are not recounted here.

2026-11-28 a meld by SpellIndex id (0.2.8317, GitHub #346): one new component module,
`test_conduit_component_meld_by_spell_index_id.py` (560 lines; 17 tests, 23 cases, written failing first), joins the
conduit component cluster's coverage list, its file list and the core map. Its borrower test melds the notched version
through the lender first, around C9 of #209, which it names.

2026-11-09 the Rift gate (no notch from this pass; documentation only; GitHub #274 step 3, 0.2.8301): two new
modules are catalogued and recorded in the core map. The component module
`test_rift_component_gate_drains_before_teardown.py` (1348 lines; 13 tests, 23 cases) joins the Aether Component
Cluster: a removal waits for an agent inside a workstation target, a viewer read and a command, newcomers at five
doors are refused at once, a drain timeout keeps the Rift with its gate closed and a retry succeeds, a self-removal
is not waited for, `Nexus.cleanup` waits under one shared deadline and logs a timeout, a thread inside passes its
own gate under an ACL refresh and a removal, and an ACL refresh waits for a paused viewer read (V1); a new call
flow, Rift Gate Drain Handshakes, names its `_Hold` points, `_Newcomer` doors and its one bounded observation window.
The unit module `test_rift_gate_thread_tickets.py` (357 lines; 5 tests) joins the Aether/Nexus/Rift Unit Cluster
with the gate's ticket model, and `test_rift_gate.py` (12 tests), uncatalogued until now, joins it for its changed
counts and drains. The agents-and-teardown module (1157 lines; 9 tests; it read 939 and 8) now asserts that W4, W6
and C3's removals wait and find 0 threads inside, drives R4's residual through the untagged `_create_frame_link`
and pins the public door's ordering; its flow, cluster entry and record follow, its test and src citations
remapped, as are the 0.2.8289 flow's src citations, which also note that the race module's nested removals pass as
self-removals. The Nexus orchestration file's `remove_rift` order starts with the drain, the viewer matrix double
and three detached Rift doubles own a `RiftGate`, and the component suite's threading names the observation
window. Counts follow the two new files: 180 `test_*.py` among 182 `.py` in the component tier, 86 in its aether
tree; 555 among 558 in the unit tier, 225 in its aether tree; 924 in the three tiers; the core set is 362 paths,
equal to the map. The twelve Rift gate and room modules ran with the GIL off (275 passed); nothing else was run.
Two test docstrings this pass found still saying a door "takes no ticket" today, written before the doors landed -
`test_an_agent_removing_its_own_rift_from_inside_call_target_is_not_waited_for` ("Today: a workstation call takes no
ticket, so this passes") and `test_an_agent_inside_a_command_passes_its_own_gate_while_an_acl_refresh_drains_it`
("Today the nested viewer read takes no ticket") - were fixed by melder_0 on 2026-11-09, in the past tense and line
for line ("Before step 3 ..."), so no line moved. Still unknown: the Unknowns section, unchanged. Map next: the
other 17 tests of the Nexus orchestration file.

2026-11-08 Rift agents and teardown (no notch from this pass; documentation only; GitHub #274, 0.2.8290-0.2.8292):
the new component module `test_rift_component_agents_and_teardown_do_not_deadlock.py` (939 lines; 8 tests) is
catalogued in the Aether Component Cluster and the component suite's protects list, and recorded in the core map:
agent code - a workstation target, a target method, the patched engine call of `execute_codegen` - waits on another
agent's command of the room and returns, a target selected from inside `cleanup_target`'s cleanup stays selected
(W5), `Nexus.remove_rift` finishes beside an agent mid-command (W4), a weak binding's collection event (W6) and a
`link_frame` refresh (C3), and an attach landing inside the removal keeps no budget count (R4's residual). A new
call flow names its machinery - `_Agent` daemon threads joined within 5 s, `_AgentTool`, and `_HandshakeLock`, a
lock stand-in that announces one watched thread's first entry - and the component suite's threading names it too.
The unit file `test_nexus_orchestration_and_lifecycle.py`, uncatalogued until now, joins the Aether/Nexus/Rift Unit
Cluster for its changed `remove_rift` order test (gate, mark, frame removal, teardown). The 0.2.8289 flow's source
citations are remapped (rift.py 559-678 and 786-854, nexus.py 3499-3557). Counts follow the new file: 179
`test_*.py` modules among 181 `.py` in the component tier, 85 in its aether tree, 922 in the three tiers; the core
set is 359 paths, equal to the map. Neither file was run by this pass. Still unknown: the Unknowns section,
unchanged. Map next: the other 17 tests of the Nexus orchestration file, which this pass did not read.

2026-11-08 the Rift races (no notch from this pass; documentation only; GitHub #274, 0.2.8289): the new component
module `test_rift_component_concurrent_attach_and_refresh.py` (271 lines; 3 tests, 4 cases) is catalogued in the
Aether Component Cluster and recorded in the core map (357 paths, equal to the map): two attaches of one frame keep
one contract and one target-frame budget count (R4), an attach whose Rift is removed inside its reservation gives it
back and raises the cleaned RuntimeError (R4), and a refresh overtaken by the removal - right after Nexus built its
sets, or at the apply's first lock entry - cleans those sets and raises (R5, two cases). A new call flow names the
nesting stand-ins: class-level monkeypatches of `Nexus._reserve_target_frame` and
`Nexus.create_frame_projection_sets_for_rift`, and `_RunBeforeFirstAcquireLock`, the Rift-side twin of
`_CleanupBeforeAcquireLock`. The component suite's protects list gains the races, and its counts follow the new file
(178 `test_*.py` modules among 180 `.py`, 84 in the aether tree; 921 in the three tiers). The module ran with the
GIL off (4 passed); nothing else was run. It is untracked at this pass. Still unknown: the Unknowns section,
unchanged. Map next: nothing outstanding from this round.

2026-11-08 the FrameLink lifecycle races (no notch from this pass; documentation only; GitHub #271, 0.2.8288):
the two FrameLink unit files, which the follow-up pass left to that lane, are catalogued in the Aether/Nexus/Rift
Unit Cluster and recorded in the core map (356 paths, equal to the map): the owned-state teardowns, the
cleaned-state reads (eight of the contract, seven of the link), two-caller cleanups through
`CleanupRecheckHandshake`, D1 - the contract's cleanup keeps `_lock` as a tombstone, so a second caller past its
outer check returns (it read "a cleanup keeps") - and D2 - the contract's four lock-guarded reads check
`_cleaned` again under the lock, overtaken before its load or while waiting on it. A new call flow names the
single-thread stand-ins, `_LockReadHook` (a data descriptor on a per-test `__slots__` subclass, in the contract
file only; it read "one copy per file, typed for its class") and `_CleanupBeforeAcquireLock`. The handshake
serves 34 tests in 31 files now (32 in 30 before), so the unit suite, the handshake entry and its record say so;
the earlier FrameLink flow is corrected in place - its test moved (149-195 now; it read 145-191, then 254-300)
and its lock note says FrameLink deletes its lock again (it read "cleanup no longer retires the lock") - and the
handshake flow's FrameLink citations moved (the contract's test 275-302, its cleanup 124-162). Every module this round
added or changed is mapped: the four new modules and the support module by the earlier passes, the 30 converted
files by subject in the handshake entry, the FrameLink files now. The two files ran with the GIL off (41 passed);
nothing else was run. Corrected the same day after the owner's decision that FrameLink's cleanup deletes `_lock`
again, FrameLinkContract keeping its lock as the documented exception: the link file lost its `_LockReadHook` and
D1 test and holds 9 tests, 15 cases (it read 10, 16) in 256 lines, recorded so; both files ran again with the
GIL off (40 passed). Still unknown: the Unknowns section, unchanged. Map next: nothing outstanding from this
round.

2026-11-08 the follow-up: the test modules no cluster listed and the files changed today with no record (no notch
from this pass; documentation only; GitHub #272): the 22 modules and the support module the earlier pass of the
day named are catalogued. Thirteen 0.2.8277 enum modules - eleven unit, the integration SystemState and
socket-cache modules - join the String Enum Compatibility and Persistence Tests component, and
`test_cleaned_strenum_657.py` the Native Enum and Cached Terminal State Contracts component (the unit suite's
key-file note read "in no cluster yet"). The Spellbook Compiler Unit Cluster gains the HIDDEN_PROVIDER strategy,
its shared renderer and the empty class list's text (0.2.8281), the Utilities Unit Cluster
`test_unresolved_input_error.py`, the Aether Component Cluster the waiting-consumer matrix, the Spellbook
Integration Cluster the one-active-spell-per-address module (0.2.8279-0.2.8280) and the class-lookup module with
its five strict xfails on GitHub #210, and the Crystallizer Integration Cluster the graft refusal;
`tests/_one_active_spell_per_address_support.py` joins the shared support component with a call flow. No new
cluster or subcomponent: one support module serving two test modules is described at the component level, as
`tests/_spell_identity_test_support.py` is. The seven files changed today without a record are catalogued and
recorded: the mediator slice, its threaded file (its torn-row detector decodes the row's token now, and a
two-commit test and two controls joined it), the policy reader and the transaction surface in the Aether
Component Cluster, the change-control module in the Aether Integration Cluster, the record lifecycle module in
the Crystallizer Integration Cluster and the record gates in the Crystallizer Unit Cluster. The Conduit
Integration Cluster now says C4 of the notch-revalidation module is a HIDDEN_PROVIDER refusal released by a
notch to another class (it read "or raise the first meld's error when the annotation does not select it"), and
that file's record says which lane did what. The suite C3 entries gain the lanes' summary lines. The core map
adds 30 records; the union, recounted from the catalogs, is 354 paths, equal to the map. Counts are unchanged
(unit 557 `.py`, 554 of them `test_*.py`; component 179, 177; integration 196, 189; 920 test modules). Found:
two catalogued fixtures - the crystallizer gates' and the SystemState recorder's - reset four roots at teardown
without booting a new Aether, and an AST scan finds 28 such teardowns in the suite (`tests_architecture` records
it as an unknown). Not mapped: the FrameLink unit files, which another lane is changing. Tests and cases are
counted by collection; nothing was run. Still unknown: the Unknowns section, unchanged. Map next: the FrameLink
unit files when that lane lands.

2026-11-08 the refused-save tests, the cleanup-recheck handshake and today's test files (no notch from this
pass; tests and documentation; GitHub #261, #269, #254, #256, #255): the tests the best-effort cache save added
at 0.2.8266, which this map named only as files no cluster lists, are mapped - the Utilities Unit Cluster gains
`test_caching_system_refused_save.py` (11 tests), the Aether Component Cluster
`test_conduit_component_refused_cache_save_does_not_fail_meld.py` (5 tests, 8 cases), the Conduit Integration
Cluster the Windows-only `test_conduit_integration_windows_held_cache_bundle.py` (4 tests, skipped elsewhere),
and the Spellbook Runtime And Binding Unit Cluster names the six refused-save cases of
`test_cache_runtime_verification.py` (the Book's save seam, the explicit save, the conjure-end save). The shared
support gains `tests/_cleanup_recheck_support.py` (`CleanupRecheckLock`, `CleanupRecheckHandshake`; GitHub
#269, the first outcome group of #206), with a C2 entry and a call flow: the 32 two-caller cleanup-recheck
tests in 30 unit files dropped their hand-made `_CoordinatedLock`, whose handshake could lose its signal; no
entry described them before, so the support entry names them by tree, not file by file, and the unit suite's
threading line says they start two real callers in an order events fix. The Spellbook Runtime And Binding
Component Cluster gains `test_spellbook_component_notch_seam_checks_incoming_first.py` (0.2.8285, 4 tests, the
fourth added later the same day), the Package Root Unit Cluster `test_package_ships_no_scratch_modules.py`
(0.2.8284) and the Repository Tooling Unit Cluster `test_lifetime_pages_name_every_existence_member.py` (1 test,
2 cases). The core map adds the seven key files, and the union, recounted from the catalogs, is 324 paths, equal
to the map (it read 300 at 0.2.8276 and stood at 317, never recounted, before this pass); six records earlier
lanes had moved are remeasured: `_codegen_system_support.py` 254, `test_spellbook.py` 5659,
`test_conduit_component_injected_provider_direct_meld.py` 295, `test_spellbook_integration_validation_system.py`
1815, `test_conduit_integration_notch_revalidation.py` 858 and `test_notch_refused_at_commit_integration.py`
626. Counts are recounted from disk (unit 557 `.py`, 554 of them `test_*.py`; component 179, 177; integration
196, 189; 920 test modules in the three tiers; every tree count in the three suites and the unit suite's
package-root count, twelve, brought to it): this pass adds three modules, and the rest of the rise from 880
comes from other lanes, whose modules include 22 that no cluster lists yet - unit
`test_transaction_type_strenum_657.py`, `test_contract_enums_strenum_657.py`,
`test_permission_policy_strenum_657.py`, `test_devops_claim_mode_strenum_657.py`,
`test_incident_enums_strenum_657.py`, `test_change_reason_strenum_657.py`, `test_target_kind_strenum_657.py`,
`test_binding_kind_strenum_657.py`, `test_parameter_di_shape_strenum_657.py`,
`test_diagnostic_severity_strenum_657.py`, `test_spell_type_strenum_657.py`, `test_cleaned_strenum_657.py`,
`test_empty_collection_strategy.py`, `test_hidden_provider_strategy.py`, `test_hidden_provider_report.py` and
`test_unresolved_input_error.py`; component `test_conduit_component_waiting_consumer_wakes_for_its_provider.py`;
integration `test_system_state_strenum_657.py`, `test_socket_cache_strenum_657.py`,
`test_one_active_spell_per_address_integration.py`,
`test_graft_refuses_an_address_the_host_frame_serves_integration.py` and
`test_class_lookup_hidden_by_a_frame_is_refused_integration.py` - and the support module
`tests/_one_active_spell_per_address_support.py`. Still unknown: the Unknowns section, unchanged. Map next: the
hidden-provider, class-lookup and one-active-spell-per-address tests of 0.2.8278 onward, the C4 case of the
notch-revalidation module among them, which the Conduit Integration Cluster entry still describes the old way.

String Enum Compatibility and Persistence Tests maps the selected old-pickle, typed-boundary,
real-cache, binding and claim-isolation checks. The 832-test result applies to its recorded cut;
whole-suite coverage and unobserved external serializers remain unverified.

2026-11-01 native-name verification (0.2.8276; value assertions updated for 0.2.8277): enum
cases pin names, order, current values, historical inputs and native case/family input; helper cases isolate cache behavior and foreign
StrEnum refusal. Real cached-state cases own normal reset/reboot and temporary filesystem custody,
record actual lifecycle acts and use public reload/load for both drivers. They assert terminal
shortfalls and zero rebuilds, with live-state and major-admission controls. The three mapped test
surfaces and their measured ranges are current; earlier unrelated unknowns and history remain.

2026-10-25 the notch fan-out race is closed (0.2.8275; TASK-2026-10-16-order_inflight_borrower_melds_against_notch_fanout): the Conduit Integration Cluster's
notch-revalidation module gains three design-2 cases and its racing test loses the non-strict xfail; the Conduit unit
notch-target tests' Book stub runs the new `after_switch` hook. C1 locs remeasured.

2026-10-25 a store files each binding's objects apart (0.2.8274;
STORY-2026-10-25-creations_store_slots_by_binding, on the owner's go): the Aether Component Cluster gains
`test_conduit_component_store_slots_by_binding.py` (9 tests, 14 cases: S2's silent form and S3-S9 of the store
probe, the same-binding slot, `meld_existing_spell` by binding and a transfer of every binding), and its rebind
entry states the fixed contract - the module's two strict xfails pass and their markers came off (6 tests, 10
cases); the Aether/Nexus/Rift Unit Cluster gains `test_creations_store_slots.py` (11 tests, 13 cases: the shelf
and its writers, the count, purge, extract and restore, concurrent first filings), the Spellbook Runtime And
Binding Unit Cluster `test_spell_store_key.py` (4 tests) and the Spellbook Compiler Unit Cluster
`test_store_key_emission.py` (4 tests: plans, doors and solo executors file under the store key). The 28 modules
that read a store or stub a spell name the store key (`tests_architecture` states it as an operational
invariant). The core map adds the four key files and re-stamps the ten records of rewritten files, the rebind
module's note with them; the record of `tests/_codegen_system_support.py` (248, 254 on disk) is not this lane's
file and is left as it is. The key-file union is 296 paths. Counts: 878 test modules in the three tiers (unit
522 of 525 `.py`, aether tree 209, spellbook tree 165, utilities tree 55, which read 54; component 174 of 176,
aether tree 81; integration 182 of 189, aether tree 51) - every module on disk counted, D-20's integration
module among them. Still unknown: the Unknowns section, unchanged. Map next: the binding-change verb and
revalidation marks of STORY-2026-10-18-revalidate_on_binding_change when that story is scheduled.

2026-10-25 `materialize_codegen` never replaces a live module (0.2.8272; TASK-2026-10-10-refuse-materializing-over-
live-modules, defect D-20): the Aether Integration Cluster gains
`test_codegen_materialize_boundary_integration.py` - a loaded core, stdlib or installed module refused and left in
place under safe, hybrid and full_access, `melder.injected_probe` and unimported stdlib and installed names refused, a
new name still materializing with no rule, a failed dotted materialize leaving no module and no parent shell, a
declared rule narrowing and a denied root refusing, and the room's builtins in the module. Unit pins join
test_codegen_materialize_verb.py (a loaded name refused before publication; the engine's builtins used),
test_synthetic_module.py (a displaced module and parent attribute restored; a displaced SyntheticModule not),
test_frame_acl_codegen_builder.py (the rules merged; malformed rules rejected), test_frame_acl_compiler_contracts.py
(the generation-roots matrix) and test_frame_acl_compiled_access_surface.py (the two fields). The core map adds the
new module. Still unknown: see Unknowns.

2026-10-25 every version of a SpellIndex is bound the way its first version was (0.2.8273;
STORY-2026-10-17-notch_moves_signature_by_incoming_key_only, on the owner's go): the Spellbook Runtime And Binding
Component Cluster gains `test_spellbook_component_index_keeps_its_first_binding.py` (11 tests, 17 cases), and its
0.2.8263 entry says a staging under another key is refused now; the Spellbook Runtime And Binding Unit Cluster gains
`test_spell_index_binding_signature.py` (5 tests, 11 cases), the Aether/Nexus/Rift Unit Cluster
`test_lookup_container_repoint.py` (4 tests) and the Crystallizer Integration Cluster
`test_graft_merge_keeps_the_target_binding_integration.py` (4 tests, 6 cases); the Crystallizer Unit Cluster names
`test_record_version_and_json_contract.py` (record 5.0.0, every older major refused) as a key file; the Spellbook
Integration Cluster's generation, index-move, separated-version and refused-notch entries follow the rule. The
suites' tests that staged a version under another binding than its index's - 36 modules across the three tiers -
stage it at the index's binding now (`tests_architecture` states it as an operational invariant). The core map
adds the five key files and re-stamps the 17 records of rewritten files, plus `test_cache_runtime_verification.py`
(843; the refused-save tests joined it) and `pyproject.toml` (248); the records of 11 files that lanes in progress
are editing are left to their landings. The key-file union is recounted from the catalogs: 292 paths (it read 284,
three short since the probe-and-purge and rebind modules). Counts: 873 test modules in the three tiers (unit 519
of 522 `.py`, spellbook tree 163; component 173 of 175, spellbook tree 81; integration 181 of 188, crystallizer
tree 19, conduit tree 47, which read 45) - the 869 of the last recount and this lane's four modules; five
untracked modules of lanes in progress are on disk and left to their landings. Still unknown: the Unknowns
section, unchanged. Map next: the store-slot tests of STORY-2026-10-25-creations_store_slots_by_binding when it
lands.

2026-10-25 dynamic imports answer to the codegen import gate (0.2.8271;
TASK-2026-10-10-enforce-import-policy-on-dynamic-imports, defect D-11, on the owner's A + B decision): the Aether
Integration Cluster's codegen entry now pins the import gate in `test_codegen_core_boundary_integration.py` (56
tests collected, up from 46). `test_hybrid_refuses_dynamic_imports_of_its_denied_roots` loses the strict xfail it
carried since 2026-10-10 and asserts the refusal, and five cases join it:
`test_dynamic_import_of_melder_is_refused_unless_full_access`,
`test_a_bare_reference_to_dunder_import_is_refused_where_an_import_list_applies`,
`test_dynamic_import_of_an_allowed_root_is_refused_under_hybrid`,
`test_dynamic_import_of_melder_runs_under_full_access` and `test_an_allowed_import_statement_executes_under_hybrid`
- a `__import__` call or bare reference refused under hybrid, the precision overlay and permissive for every root
(allowed roots included, since they are reached through import statements), `__import__` kept usable under
full_access, and an allowed root's import statement still executing. The file carries no active strict xfail now;
the core map remeasures the integration module (544). Still unknown: see Unknowns.

2026-10-25 a rebind while the removed definition's objects are alive (no notch; tests and documentation only;
TASK-2026-10-25-rebind_while_old_objects_are_alive_tests, on the owner's request): the Aether Component Cluster
gains `test_conduit_component_rebind_while_old_objects_are_alive.py` (6 tests, 10 cases: two known gaps of
STORY-2026-10-18-revalidate_on_binding_change as strict xfails - a `many` rebound under other disposal names has its
new objects disposed with the removed definition's list, at a root's teardown and at a lesser's pool return; a held
`unique` or `unique_per_conduit` rebound as `many` fails its next meld with AttributeError and loses the object it
built - and four controls that pass); the core map adds it, Information Sources lists it and the key-file union
gains one path. Counts are recounted from disk (unit 520 `.py`, 517 of them `test_*.py`; component 174, 172;
integration 187, 180; 869 test modules in the three tiers): this lane adds one component module. The Component Test
Suite's tier line (169 of 171, from 2026-10-19) and its aether-tree count (77) are brought to the recount (172 of
174; 80); its spellbook-tree count (78) is left as it was, and the disk holds 80. Still unknown: the Unknowns
section, unchanged. Map next: S3's tests when its fix lands, which takes these markers off.

2026-10-25 purge and the live-creation probes by spell_id (0.2.8269;
STORY-2026-10-25-probe_and_purge_reach_every_version): the Aether Component Cluster gains
`test_conduit_component_probe_and_purge_reach_every_version.py` (24 tests, 37 cases: a parked version's objects
probed and purged by its spell_id in the store and under the authority its existence selects, for every lifetime,
from roots, lessers, spellspaces, cluster leaders and borrowers, with the refusals that stay) and the Conduit
Integration Cluster `test_conduit_integration_probe_and_purge_during_notches.py` (probes and purges racing notches
from the lender and an index-link borrower, the GIL off and on); the core map adds both and Information Sources
lists them. Counts are unchanged: the recount of this date already took both in. Still unknown: the Unknowns
section, unchanged. Map next: the meld-identity tests of STORY-2026-10-17-notch_moves_signature_by_incoming_key_only
when its fix lands.

2026-10-25 the release's provenance (no notch; CI, tests and documentation only;
STORY-2026-10-25-pypi_trusted_publishing_and_provenance): the Repository Tooling Unit Cluster gains
`test_release_provenance.py` (29 tests, 68 cases: the release policy and the publisher job it reads; the run identity
of a published release at its tag and of a dispatch on prod with no tag, every refusal; the upload's attempt; the
exact release signer, every claim on its own, a candidate's certificate refused; PyPI's real release attestation of
the verifier's wheel reproduced claim for claim; pypi.org's Integrity API without credentials, its 404 and redirect
refusals; the `release:` verdicts; the tag-checked files; the whole check end to end with its report; the command
line) and protects the PyPI Trusted Publishing posture, `Release / provenance`, the two `id-token: write` holders
and no retired upload token in any workflow; a call flow describes the end-to-end harness, and the candidate flow's
script citation is remeasured. The core map adds the module and remeasures `conftest.py` (85) and
`test_workflow_contracts.py` (1114); the key-file union is 284 paths. Counts are recounted from disk (unit 520
`.py`, 517 of them `test_*.py`; component 173, 171; integration 187, 180; 868 test modules in the three tiers): this
lane adds one unit module, and the count also takes in
`test_conduit_component_probe_and_purge_reach_every_version.py` and
`test_conduit_integration_probe_and_purge_during_notches.py`, which no cluster lists yet.

2026-10-25 the codegen presets' file posture (0.2.8270; TASK-2026-10-10-deny-file-access-under-safe-codegen,
defect D-10): the Aether Integration Cluster's codegen entry pins every profile's file posture in
`test_codegen_core_boundary_integration.py` (46 tests, D-11's four strict xfails among them) - `open` called or
named refused under safe, hybrid, the precision overlay and the engine's no-projection default and run under
permissive and full_access; `io.open`, `os.open` and pathlib writes following each import list, hybrid's included
now that `pathlib` is a permissive extra - and `test_safe_profile_refuses_writing_files` passes without the strict
xfail it carried since 2026-10-10. The Aether/Nexus/Rift Unit Cluster protects the compiled `open` deny per preset,
`pathlib` as a permissive-only import root, the no-projection default and the runtime builtins of the safe tuple
(new tests in three existing modules, named in its entry and in Information Sources). The core map remeasures the
integration module (456); the key-file union stays 283 paths, and this lane adds no module, so the counts are
unchanged.

2026-10-25 the candidate's provenance (no notch; CI, tests and documentation only;
STORY-2026-10-24-testpypi_trusted_publishing_and_provenance): the Repository Tooling Unit Cluster gains
`test_candidate_provenance.py` (163 tests: the strict DER reader and the signing certificate's claims, on PyPI's
recorded attestation of the pypi-attestations wheel and on certificates built byte by byte; every claim, the legacy
ones included; the run's identity and the publish job's upload record; the Integrity API's retries, redirect and
404 refusal; the publisher record and the statement; the hashed lock, the controls and the verifier process; the
whole check end to end with its report; the command line; the expected publisher read from the workflow; the
verifier read as source) and protects the TestPyPI Trusted Publishing posture, `RC / provenance` and the
standard-library rule for `.github/scripts/`; a call flow describes the end-to-end harness. The core map adds the
module and remeasures `conftest.py` (79), `test_workflow_contracts.py` (1048), `test_candidate_publication.py`
(565) and `test_ci_policy.py` (604, unchanged); the key-file union is 283 paths. Counts are recounted from disk
(unit 519 `.py`, 516 of them `test_*.py`; component 172, 170; integration 186, 179; 865 test modules in the three
tiers): this lane adds one unit module, and the count also takes in
`test_conduit_integration_windows_held_cache_bundle.py`, which no cluster lists yet.

2026-10-24 a `many` belongs to the scope that built it (0.2.8267;
STORY-2026-10-24-remove_many_child_holder_ownership): the Aether Component Cluster swaps
`test_conduit_component_many_child_disposed_with_its_holder.py` for
`test_conduit_component_many_child_belongs_to_the_scope_that_built_it.py` (24 tests: on every route the scope that
melded a holder records its `many` child and disposes it once when it ends, controls, the specializer), and the
Conduit Integration Cluster swaps `test_conduit_integration_many_child_disposed_with_its_holder.py` and
`test_conduit_integration_holder_children_lifetime.py` for
`test_conduit_integration_many_child_belongs_to_the_scope_that_built_it.py` (2 tests: a borrower and a cluster
member) and `test_conduit_integration_holder_cleanup_leaves_its_many_children.py` (10 tests: purge, transfer, the
child spell's purge, a failing child, teardown order); the unit `test_creations_holder_children.py` (thirteen
record cases) is deleted with the record, and the Spellbook Compiler Unit Cluster's lowering and door-held entries
say a miss registers its children in the innermost scope. The six changed or new modules are remeasured in the
core map; the key-file union stays 282 paths (three swapped one for one). Counts are recounted from disk (unit 518
`.py`, 515 of them `test_*.py`; component 172, 170; integration 185, 178; 863 test modules in the three tiers): this
lane removes one module net, and the count also takes in the two 0.2.8266 regression modules
(`test_conduit_component_refused_cache_save_does_not_fail_meld.py`, `test_caching_system_refused_save.py`), which no
cluster lists yet.

2026-10-24 Melder's runtime-dependency pins in CI (no notch; CI and documentation only): the Repository Tooling
Unit Cluster also protects those pins - every test manifest and the speed manifest pin each declared name, and
both installed-package probes install the wheel beside the running release's pins and run `pip check` - and the
C1 extents of `test_workflow_contracts.py` (954), `test_candidate_publication.py` (530) and
`test_python_runtime_matrix.py` (539) are remeasured. The module inventory is unchanged: the tests extend
existing files.

2026-10-24 Python 3.15 cells and publication without a test rerun (no notch; CI and documentation only): the C1
extents of `test-runtime.yml` (175) and `test_workflow_contracts.py` (943; the publication contract now asserts
no runtime test run and no Codecov branch override) are remeasured, and the CI qualification flow's citation
into `test-runtime.yml` points at the run step again (76-79; it read 70-73).

2026-10-19 FrameLink cleanup guard (test-only): the Aether/Nexus/Rift unit entry and a focused call flow
describe the deterministic acquisition-boundary stand-in. It completes a real cleanup before the outer
acquisition proceeds, replacing a timed two-worker arrangement that could strand a worker on failure.

2026-10-19 queue deadline regression (test-only): the managed-pool unit entry describes its controlled clock
and wake-ups, replacing a scheduling-sensitive elapsed-time assertion. Its C1 extent was remeasured; the
production timeout contract and the existing real-thread tests are unchanged.

2026-10-19 cluster admission (0.2.8265): the Aether unit and integration clusters describe callback progress,
retry after failed registration, and deterministic same/two-cluster competition. The original natural
schedule is retained and now requires exactly seven rejections. Both edited test modules are measured in
the core map; the module inventory is unchanged because the tests extend existing files.

2026-10-19 staging keeps the active signature (0.2.8263; STORY-2026-10-17-staged_version_releases_active_signature):
the Spellbook Runtime And Binding Component Cluster gains
`test_spellbook_component_staged_version_keeps_active_signature.py` (6 tests: staging after and before conjure, an
index move back, a lone parked cleanup, another Book's key, a version staged under its own key), a key file with a
code-map record. Counts are recounted from disk (component 169 of 171; 861 test modules in the three tiers); the
core key-file union is 279 paths.

2026-10-19 a refused notch moves nothing (0.2.8262; STORY-2026-10-17-failed_notch_keeps_switch_without_borrowers):
the Spellbook Integration Cluster gains `test_notch_refused_at_commit_integration.py` (14 tests: a
self-dependent and an ambiguous-provider version refused with nothing moved - lender, borrower, address claims,
Nexus, the research journal - a retry, a notch back, a sound notch after, a minted index, the Book flag) and the
Utilities Unit Cluster `test_spellbook_validation_error_preface.py` (11 tests: the preface's place and its
refusals), each a key file with a code-map record. Both modules were on disk and counted before (unit 514 of
517, integration 178 of 185; 860 test modules in the three tiers); the aether integration tree's count is
recounted from disk (50; it read 49). The core key-file union is 278 paths.

2026-10-19 cleanup releases the contracts (0.2.8261; STORY-2026-10-17-parked_cleanup_leaves_borrower_copies):
the Spellbook Integration Cluster gains `test_cleanup_releases_contracts_integration.py` (10 tests: a parked
index-link member and the unlink after it, a notch to the version staged again, a parked and a sole granted
version, the Spellbook's own door parked and sole, a lesser conduit's call, the live-version order, a refused
cleanup) and the Spellbook Runtime And Binding Component Cluster
`test_spellbook_component_dispose_spell_releases_contracts_first.py` (3 tests: the hook's place, never on a
refusal, a raising hook), each a key file with a code-map record. Counts are recounted from disk (component
168 of 170, integration 178 of 185; 860 test modules in the three tiers); the core key-file union is 276
paths.

2026-10-19 a Book's teardown retires its parked versions (0.2.8260;
STORY-2026-10-17-book_teardown_leaves_parked_versions_uncleaned): the Spellbook Integration Cluster gains
`test_book_teardown_retires_parked_versions_integration.py` (8 tests: a parked version on a shared index and
alone in a minted one, with the frame kept and collapsed; a version parked before conjure under a direct Book
cleanup; an active and a parked managed version; two controls), a key file with a code-map record. Counts are
recounted from disk (integration 177 of 184, spellbook tree 54; 858 test modules in the three tiers); the core
key-file union is 274 paths.

2026-10-19 the minted index is registered (0.2.8259; STORY-2026-10-17-minted_index_missing_from_frame_registry): the
Spellbook Integration Cluster gains `test_separated_version_is_known_to_its_frame_integration.py` (12 tests: the
version found, granted and transferred by spell_id, parked and notched active; a second bind refused in the frame
and across frames; the root's teardown; the move back; residency), a key file with a code-map record; the residency
unit file's record is remeasured (a selected version no lineage tracks reads parked). Counts are recounted from disk
(unit 514 of 517 `.py`, component 167 of 169, integration 176 of 183, spellbook tree 53; 857 test modules in the
three tiers); the core key-file union is recounted from the catalogs (273 paths; it read one short since 0.2.8256's
key file).

2026-10-18 spell identity is the code (0.2.8257-0.2.8258; S1 and S2 of EPIC-2026-10-18-spell_identity_is_the_code):
the Spellbook Runtime And Binding Unit Cluster gains `test_spell_code_digest.py` (35 tests, 69 cases),
`test_spell_code_digest_libraries.py` (9) and `test_binding_manifest.py` (7 tests, 20 cases), and its bind,
fingerprint and managed-option bullets now describe the code digest instead of the retired fingerprint; the
Crystallizer Unit Cluster gains `test_spell_crystal_binding_hash.py` (3, record 4.3.0); the Spellbook Runtime And
Binding Component Cluster gains `test_spellbook_component_spell_identity.py` (8); the Crystallizer Integration
Cluster names `test_ordered_disposal_replay.py` (6 tests, 23 cases) as a key file; the shared support gains
`_spell_identity_test_support.py` (`version_of`), which the suites use where a test bound one class twice; the
Spellbook Integration Cluster names the managed binding's three binding hashes and generation 23; the mock harness's
spell double carries a binding hash. Each new key file has a code-map record, so the core set is 272 paths, equal to
the code map. Every code-map range was checked against disk on this pass and 21 records of rewritten files were
re-stamped. Counts are recounted from disk (unit 514 of 517 `.py`, crystallizer tree 49, spellbook tree 161;
component 167 of 169, spellbook tree 78; integration 176 of 183, spellbook tree 53; 857 test modules in the three
tiers).

2026-10-18 direct cleanup refusal (0.2.8256; STORY-2026-10-17-direct_cleanup_of_active_member_orphans_parked_versions):
the Spellbook Integration Cluster gains `test_direct_cleanup_refuses_active_member_with_parked_versions_integration.py`
(9 tests: both direct doors refused with nothing changed, `cleanup_spell`'s message, the three remedies, the
sole-member controls), a key file with a code-map record. Counts are recounted from disk (unit 510 of 513
`.py`, utilities tree 54; integration 175 of 182, aether tree 49, conduit tree 45, spellbook tree 52; 851 test
modules in the three tiers). Besides this lane's module they take in the two red-test modules written for the
held STORY-2026-10-17-failed_notch_keeps_switch_without_borrowers (one unit, one integration;
18 tests that fail until that story lands and catalogues them), and the conduit tree's count, one short since
0.2.8254's module.

2026-10-18 managed settings leave the spell_id (0.2.8254; part A of
STORY-2026-10-17-release_routes_parked_version_objects_to_active_pool): the Conduit Integration Cluster gains
`test_conduit_integration_managed_settings_rebind.py` (3 tests: the settings-only re-stage refused, the rebind that
keeps one spell and pool, a mode change that destroys nothing), a key file with a code-map record; the Managed Spell
Pools Unit Cluster names the pool's ten rebind tests, the rebinding ninth thread of the stress file (its flow gains
the case) and the store's rebind after the store lock; the Spellbook clusters name the fingerprint without the
settings and the cache history ending at 22; the crystallizer and conduit clusters say their second versions now
differ in identity. Ten records are remeasured; counts are recounted from disk (integration 173 of 180; 848 test
modules in the three tiers). The core set is 264 paths, equal to the code map.

2026-10-17 lookup by spell_id is exact (0.2.8253): the Aether/Nexus/Rift Unit Cluster gains
`test_command_system_spell_id_lookups.py` (the Rift rooms' spell_id and source-id lookups over doubles, 12
tests), the Spellbook Runtime And Binding Component Cluster
`test_spellbook_component_find_spell_by_spell_id.py` (the exact Book lookup, 10 tests; renamed from the
uncatalogued `test_spellbook_component_find_spell_by_id.py`), the Spellbook Integration Cluster
`test_spell_id_lookup_returns_that_spell_integration.py` (a lender and borrower world, 10 tests) and the Aether
Integration Cluster `test_rift_spell_id_lookups_return_that_spell_integration.py` (a capability room, 4
tests), each a key file with a code-map record; the Unit, Component and Integration suites name the
protection. Fix #1's codemod renamed the lookups in 82 test files; two of them grew a line where a comment
about the old answer became history, and their records (`test_conduit_integration_release_managed_spell.py`,
`test_conduit_integration_notch_revalidation.py`) are remeasured. Counts are recounted from disk (unit 509 of
512 `.py`, aether tree 208; component 166 of 168; integration 172 of 179, aether tree 48, rift tree 4; 847
test modules in the three tiers). The core set is 263 paths, equal to the code map; the 0.2.8251 entry had
added a key file without moving the count from 258. Left stale on purpose: the record of
`test_spell_managed_quantity_stamp.py` (152 lines; 185 on disk), which changed with
TASK-2026-10-16-stamp_test_boots_its_own_aether and is that task's successor's to update.

2026-10-16 one version, one copy (0.2.8251): the Spellbook Runtime And Binding Unit Cluster names the three
removal tests in `test_spellbook.py`, the Component Cluster the contracts test that now removes the active copy by
its own spell_id, and the Spellbook Integration Cluster the unlink after a notch in either member order and the
grant removal, with `test_spell_index_meld_and_contract_lifecycle.py` as a key file and a new code-map record; the
records of `test_spellbook.py` and `test_spellbook_component_contracts.py` are remeasured.

2026-10-16 contract recheck on notch (0.2.8250): the DevOps Control Plane Unit Cluster gains
`test_spell_system_states_dependent_walk.py` (the downstream walk, 17 tests) and the Conduit Integration Cluster
`test_conduit_integration_notch_revalidation.py` (contract consumers and dependents following notches, grants
and uncontracts, 16 tests, the meld-vs-notch race among them as a non-strict xfail), each a key file with a
code-map record. The Spellbook Runtime And Binding Unit Cluster names the Book's contract marks and the meld
gate's catch-up (`test_meld.py`, whose five tests of the retired per-meld scan are replaced by three), the
Spellbook Compiler and Utilities Unit Clusters the lost-provider report, the Spellbook Runtime And Binding
Component Cluster the snapshot parity notch event, and the Multithreading Integration Cluster the explicit
mark; the Unit Test Suite and the Integration Runtime Suite name the protection. The records of
`test_spellbook.py`, `test_spellbook_component_spellbook.py`, `test_spellbook_validation_error.py` and the
mid-resolution file are remeasured. Counts are recounted from disk (unit 508 of 511 `.py`, aether tree 207,
spellbook tree 158; integration 170 of 177, conduit 44, spellbook 51; 844 test modules in the three tiers); the
two spellbook counts, the core section's module count (838) and the core set (252, while the catalog held 256)
had not followed the 0.2.8248 and 0.2.8249 entries. The core set is now 258 paths, equal to the code map.

2026-10-16 public notch target (0.2.8249): the Spellbook Runtime And Binding Unit Cluster gains
`test_conduit_notch_target.py` (16 tests: the spell_id resolved and passed on, every refusal with nothing started,
the in-window re-check) and the Spellbook Integration Cluster `test_notch_spell_by_id_integration.py` (10 tests:
the loop and its revert by spell_id, the no-op, the foreign targets refused with both indexes intact, an
index-linked borrower following), each a key file with a code-map record; the Unit Test Suite and the Integration
Runtime Suite name the protection. On the owner's extension the same two clusters gain
`test_conduit_index_move_target.py` (16 tests: the index moves' argument checks and spell_id resolution, nothing
started on a refusal) and `test_index_moves_by_spell_id_integration.py` (10 tests: add and remove by spell_id, the
refusals with both indexes intact), each a key file with a code-map record, and the notch files say spell_id. The
module counts are recounted from disk (unit 507 of 510 `.py`, aether tree 206; component 166 of 168; integration
169 of 176, aether tree 46; 842 test modules in the three tiers).

2026-10-16 parked versions wired at conjure (0.2.8248): the Spellbook Runtime And Binding Unit Cluster gains
`test_spellbook_creation_system_parked_versions.py` (the parked stamp, 9 tests) and the Spellbook Integration
Cluster `test_spellbook_integration_parked_before_conjure.py` (every family staged before or after conjure, 27
tests), each a key file with a code-map record; the cache-schema test expects generation 21; the records of the
managed lowering, meld-door and transfer-stamp files are remeasured (their assertions and docstrings follow the
new missing-pool text and the conjure stamp). The three suites' module counts, left at 2026-10-15 by the entry
below, are recounted from disk (unit 505 of 508 `.py`, component 166 of 168, integration 167 of 174; 838 test
modules), and the core set is 252 paths, equal to the code map.

2026-10-16 non-resolvable definitions (0.2.8247): a new DevOps Control Plane Unit Cluster carries the
capability-flag and Book-flag unit tests (`test_spell_system_states_non_resolvable.py`,
`test_risk_manager_non_resolvable.py`), the Aether Component Cluster gains
`test_non_resolvable_validation_flag_component.py`, and the Unit Test Suite names the cluster. Of the five test
files whose doubles follow the new `register_index` keyword, the two the map lists (`test_spellbook.py`,
`test_spellbook_component_spellbook.py`) are remeasured; the registry stub in `test_risk_manager.py` answers the
published set. The core set is 250 paths, equal to the code map; tier and subtree counts are recounted from disk
(836 test modules in the three tiers; unit aether 204, component aether 77).

2026-10-15 managed spells (0.2.8241-0.2.8246): the lane's 28 test files join the catalog - a new Managed Spell
Pools Unit Cluster (the pool and its stress file, the Creations pool map and discard, the release registry and
its stress file, the lease, the meld doors and the transfer stamps), dated Protects lines in ten existing
clusters (key files in nine), a line in each suite and a stress flow; the nine test files the lane changed are
named where their contracts sit. The core set is 247 paths, equal to the code map. Every code-map extent was
checked against disk: the 28 new records were measured and the 20 stale ones remeasured - 19 were already stale
at the 0.2.8240 commit, one (`test_scan_bind_option_parity.py`) is this lane's - and every other record matched.
Tier and subtree counts are recounted from disk: 833 test modules in the three tiers; four subtree counts had
not followed earlier lanes (unit aether and spellbook, component spellbook, integration conduit).

2026-10-14 slotted lifetimes (0.2.8236-0.2.8240): the Conduit Integration Cluster gains
`test_conduit_integration_cluster_member_lifetime.py` (eleven cluster-lifetime cases) and
`test_conduit_integration_holder_children_lifetime.py` (ten holder-record cases), and
`test_conduit_integration_transfer_ownership.py` pins the transfer default; the unit tier gains
`test_creations_holder_children.py` (thirteen record cases), and the cluster, cloud, facade, creations and site-plan
modules gained cases. Only the three integration code-map entries were measured.

2026-10-14 quiet-pool decay clock (no notch; tests only): `test_kernel_pool_elastic_retention.py`'s fake clock
starts on a whole second at or after the real monotonic time, so every whole-second advance and every deadline
the pool derives from it is exact; from a real-valued origin the advance to the settle time fell one ulp short (or
read the burst's miss one ulp inside the pressure window) for about 0.2-1% of origins and the quiet-pool test saw
no decay step. Only that file's code-map range was measured.

2026-10-14 holder-owned many children (0.2.8235): the Aether Component Cluster gains
`test_conduit_component_many_child_disposed_with_its_holder.py` (each slotted holder's `many` child recorded in and
disposed with the holder's owner; the specializer building one child) and the Conduit Integration Cluster
`test_conduit_integration_many_child_disposed_with_its_holder.py` (borrower and cluster member); the Spellbook
Compiler Unit Cluster's site-plan test pins a miss's children to the holder's store. The core set is 217 paths and
the tier counts are recounted from disk (802 test modules in the three tiers; the unit tier's 4 and 7 of the
component tier's 8 new modules came from earlier lanes). Only the two new code-map entries and the touched
`test_site_plan_lowering.py` were measured; 15 other stale ranges here and 2 in tests_architecture are left as
found.

2026-10-12 elastic pool retention (0.2.8234): the Aether Component Cluster gains
`test_kernel_pool_elastic_retention.py` (repeat bursts, the 256 cap, decay and catch-up on the root pool, prewarm
past 20) and the Utilities Unit Cluster's elastic-pool files carry the new algorithm, one test per rule; two tests
that force a pool to keep nothing now set its baseline and ceiling too.

2026-10-10 core-protection review regression suite (no notch; tests only): five new files pin the review's
findings - the custody boundary around a nested virtual environment (unit crystallizer), the registration
guard's string identity (unit spellbook), recorded site-package leaves staying readable (integration
crystallizer), research lanes leaving the running world alone (integration mutation_research) and a codegen
characterization around the core - not protection - holding two known gaps under strict xfail (integration aether).
Each joins its cluster's key files, so the C1 core set is 214 paths; the tier and tree counts they change are
recounted from disk (789 test modules in the three tiers). Only the five new code-map entries were measured.

2026-10-10 scan_bind option parity (0.2.8228): two new files join the spellbook clusters - the decoration
contract, parity with direct bind and own-declaration discovery (unit), and scanned registrations over real Book
wiring, including a failed scan's registrations in all five transaction modes (component). The C1 core set gains
them and `test_contract_mutation_during_meld_resolution_integration.py`, the 0.2.8227 regression that joined the
multithreading cluster's key files without a code-map entry (209 paths; the stated 206 had matched the map, not
the 207-path union). Tier and tree counts are recounted from disk (784 test modules in the three tiers); several
had not followed earlier lanes' files: the three tier totals, the unit aether and spellbook trees, the component
aether and spellbook trees and the integration aether, crystallizer, multithreading and spellbook trees. Only the
three new code-map entries were measured in this pass.

2026-10-06 speed tests beside CI (no notch): the speed tests left ci.yml for their own workflow, so the three CI
test modules this change rewrote, `test_ci_policy.py`, `test_workflow_contracts.py` and
`test_source_qualification.py`, carry remeasured C1 extents.

2026-10-05 manifest-driven CI (no notch): the per-run Python matrix unknown is resolved - the test manifests
in `.github/python/tests/` name every release CI runs. The two CI test files this change rewrote,
`test_workflow_contracts.py` and `test_python_runtime_matrix.py`, carry remeasured C1 extents; the other
github_workflows extents were not remeasured in this pass.

2026-10-01 frame lookups and read accessors (0.2.8208, documented now): the two files that landed with them
join their clusters - the noncreating frame lookups with the frame and conduit reads (integration) and the
configuration read accessors (unit) - and the C1 core set (206 paths). Tier counts re-counted, unchanged.

2026-09-30 injected dependencies (0.2.8215): two new files - the first direct meld of a dependency bound after
conjure, across scopes, lifetimes, caching and the SpellSpace door (component), and the target pass's
dependency flags (unit) - plus deferred-lane rows in the aether tree's `test_meld.py` (four new; four existing
rows now make their spell a Phase 5 root). The C1 core set gains the two key files (204 paths). The tier
counts are remeasured: several had not followed earlier lanes' new files (unit, component and integration
totals and the aether, crystallizer, spellbook, utilities and conduit trees).

2026-09-30 per-frame spell worlds (0.2.8213-0.2.8214): three new files - the regime-in-force read (component),
restore stage 1's regime branches and per-Book translation (unit), and per-frame worlds recorded and restored in
fresh worlds (integration) - plus the regime rows in the existing Aether twin integration file. New rows in the
reload-lane, persistence profile and system, record-sink, spell-crystal, impact and retarget unit files; seven
custody stubs gained `custody_key` (the profile stub also takes a frame) and two spell doubles `aetheric_frame`,
which the record now reads. The C1 core set gains the four key files and 2 catalog key files it had
missed before this pass, so it is the union again (202 paths); touched extents are measured.

2026-09-30 root configuration guards (0.2.8209-0.2.8212): six new files - root configuration value snapshots
(unit), the sealed Aether regime and the active-Nexus refusal (component), the conjure refusal before
settlement with its prediction table (component), and restores into live worlds over a sealed regime and over
an active Nexus (integration). Two `test_nexus.py` rows that re-activated the live Nexus with another policy as
setup now deactivate it first; what they assert is unchanged. The test-file extents are measured.

2026-09-28 mediator teardown contract: retired the session and component tests that required eight
callers to destroy one object simultaneously. Coverage now verifies owner-serialized, repeatable
teardown, session-owned records, borrowed-holder survival and public entry rejection after cleanup.
Runtime cleanup and lock handling are unchanged; entry checks do not confer a lifetime lease.

2026-09-28 document index: eight deterministic regressions cover concurrent reads during key-map
construction and recovery after a failed construction, across all four shipped views. The original
mixed index/text/adjacency contention test is retained; readiness claims no longer treat two writes as atomic.

2026-09-28 qualified-name validation: strategy unit tests compare canonical addresses, including
case/default normalization and pass caching. Public integration regressions verify exact classes after
conjure in both postures, discovery-only twins and genuine address refusal. Contracted tests now require
distinct addresses to remain valid before and after unlink. The two Fault-A xfails are regular regressions.

2026-09-27 scope exits (0.2.8203): `test_conduit_component_scope_exit_dispose.py` and
`test_spellspace_component_lease_release.py` joined the Aether Component Cluster (`with conduit:` as a
dispose scope, finish-then-raise exits, children-first pool return, idempotent soft cleanup, the SpellSpace
lease flag), and `test_cleanable_cleanup_contexts.py` the Utilities Unit Cluster (cleanup contexts let errors
propagate). `test_conduit_integration_disposal_failures.py` now expects conduit cleanup to raise its disposal
failures after finishing (remeasured, 142 lines); the rewritten lock and root `with` tests sit in files this
map keeps below cluster level (`test_conduit_lifecycle.py`, `test_conduit_integration_public_api.py`).

2026-09-27 disposal failures (0.2.80): `test_conduit_integration_disposal_failures.py` joined the Conduit
Integration Cluster (real conduit cleanup and managed SpellSpace exit run every disposal method after one
fails). The unit regression `test_creations_disposal_failure_aggregation_regression.py` and the updated
creations and component purge tests sit in files this map keeps below cluster level.

2026-09-27 conduit lookup coverage (0.2.79): `test_aether_named_lesser_lookup.py` joined the Aether Integration
Cluster (named lessers by name, anonymous and nested lessers by id, root-named lookups, returned scopes, frame
errors); the Aether/Nexus/Rift Unit Cluster's command-system lookups now resolve through Aether's live lookup.
Unit coverage of the lookup family, the Cloud listing and the snapshot ward walk sits in files this map keeps
below cluster level (`test_aether.py`, `test_conduit_cloud.py`, `test_conduit_ward.py`).

REFRESHED 2026-09-26 (paired with the `tests_architecture` refresh). Every C3 entry
and every test C2 cluster now carries a `Protects:` line naming the behaviour it
guards, read from the tests' own docstrings and names. New: the CI driver in the
runner component, an Experimentation And Profiling Trees component (local only),
C2 clusters for the package root, build assets, utilities (unit and component),
repository tooling, conduit, multithreading and live-sim lanes, and the CI and
concurrent-writer flows. Corrected: the `codex*` exclusion claim (no such entry),
the singleton-reset flow (a reset boots nothing; three class-level Aether caches;
`Conduit._aether` assignments are inert), and every tree count. The index commands
moved out of `## Indexing` (portability rule). melder_2's two 0.2.73 tests (door-held
first builds) are included. C1 ranges remeasured and the core
set rebuilt as the union of the Key Files lists. Open: the per-run CI matrix, the
tracked generated experimentation packages and the six `bundle.json` leftovers.
Next to map: the conduit integration lane per file, and the aether unit tree (183
modules) below cluster level.

2026-09-26 compiler pool reads: `test_compiler_pool_snapshot_reads.py` joined the
Spellbook Compiler Unit Cluster (see `### Flow: Concurrent-Writer Stand-In`).

2026-09-26 override site-plan lane: `test_site_plan_lowering.py` (key-set plan lowering and runtime
contracts: demand, placement and misses, guard order, call shape, unresolved inputs, disposal lists, lock-free
hits) joined the Spellbook Compiler Unit Cluster and `test_spellbook_component_override_key_set_plans.py`
(override and normal melds through real conjures, fresh and cached, both plan families) the Spellbook Compiler
Component Cluster. `test_dag_index.py` now covers `PathRegistry` only. Tests of retired code (SpellOverrider,
DagIndex targeting, the socket-reference sanity strategy, the old override and normal emitters) are gone. Stale
C1 ranges across this map were re-measured.

2026-09-26 spell-id stability and cache restage tests: address-free fingerprint unit contracts, a
two-interpreter id check and fresh-world cache sequences (provider change, live-set bundle, full hit,
function provider) joined the Spellbook runtime/binding clusters.

2026-09-26 annotation integrity guard: `tests/_annotation_audit_support.py` (static AST pass plus a
subprocess dynamic pass) and `tests/unit/melder/test_annotation_integrity.py` keep every annotation in
`src/melder` evaluable once its `TYPE_CHECKING` imports are bound. Added to Shared Test Support and the
C1 Code Map; measured on the device tree it reports zero findings.

RECOMPOSED 2026-08-02 to the Required Section Contract.

- `## Indexing` ADDED; it did not exist. Both test indexes had been STALE for an
  extended period - 115 recorded lines against a live 386 here, 140 against 767
  there - so every range they offered was wrong while still parsing.
- `## C1 Code Map (Key Paths)` RENAMED to `## C1 Code Map (Core)` and REBUILT as
  118 measured entries. It is now exactly the deduplicated union of every
  `Key Files (C1)` list; it previously named 18 paths, had no ranges, and was
  not the union of anything.
- TWENTY DIRECTORY CITATIONS removed from `Key Files (C1)`. They covered whole
  trees - one named a directory holding 181 test modules - and a directory
  carries no range and cannot be remeasured. WHAT REPLACED THEM IS THE POINT: a
  test component's key files are its HARNESS AND SUPPORT SURFACES (conftests,
  benches, mock packages, shared builders), not its 638 `test_*.py` modules.
  The modules are the component's CONTENT and are now counted per entry rather
  than cited, because a core set that lists the entire tree is not a set anyone
  can verify.
- Directory paths that remain in prose are written WITHOUT backticks, so a
  citation checker cannot mistake a description for a claim.
The tests layer is now mapped as a real multi-tier system with reusable
support/harness components. The most important recent addition is the
static/capability Rift JSON bench layer, which makes AR room-mode behavior
re-enterable from docs instead of only from code and board history.
