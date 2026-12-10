# Exploratory Style 2: Existing `.py` Repository -> Safe 2-Phase Scan -> Concurrent Rift Evolution -> Atomic Sync Emit

- **Parent Epic:** [`00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md`](./00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md)
- **Verification Step:** Step 11 (End-to-End Synthesis Check After Subsystem Verifications `04`–`10`)
- **Status:** Proposed Investigation Walkthrough — Verify Against Codebase & RAISE to Mark

---

## 1. What Style 2 Is & Why Hand-Waving It Fails Immediately

In **Exploratory Style 2**, an engineering team already has an existing Python repository on disk (e.g., `C:\repos\payments` with `pyproject.toml`, `.venv`, `src/payments/`, `tests/`, CRLF/LF conventions, and human developers editing files in PyCharm/VS Code). They want to:
1. **Ingest ("Scan") the repository into a live Melder `AethericFrame`** safely, without executing top-level side effects (`wipe_staging.py`, `uvicorn.run()`), without misnaming `src/payments/checkout.py` as `src.payments.checkout`, without polluting Userland `sys.modules`, and **without** forcing developers to add `@scan_bind` decorators across 80 existing plain-Python files first.
2. **Evolve the system live in RAM** across concurrent `Rift` overlays on `Python 3.14t`—adding new modules (`payments.pricing`), editing DTOs (`payments.models`), refactoring co-dependent services (`StripeGateway` + `CheckoutService`), reconciling parallel edits to different classes in the same module, and validating via `WorkspaceEmitter.export_rift_overlay(tmp_dir)` (`pytest` / `pyright` / `ruff`) before promoting atomically via `PROMOTE_GROUP`.
3. **Emit ("Sync") promoted changes back to `C:\repos\payments`** as clean, runnable, git-diffable Python—regenerating `src/payments/_melder_wiring.py` so DI bindings survive process exit, skipping unchanged files so IDE file-watchers don't thrash, preserving `\r\n` vs `\n` line endings, unlinking retired module files, and **refusing upfront** if a human modified a target file on disk since scan time.

### What Exists Today vs. What Is Missing (`melder 0.2.8316` Reality Check)
- [`UserSourceCustodyStrategy`](../../src/melder/crystallizer/crystal_analysis/custody/user_source_custody_strategy.py) (`lines 153–282`) is **not** a scanner: it only walks imports *after* a `Spell` has already been imported and bound, though its `(user_root_paths, environment_root_paths)` `.venv`-exclusion logic is directly reusable.
- [`Scan.scan_module`](../../src/melder/aether/spellbook/bind/scan.py) (`lines 650–676`) refuses package traversal and only inspects one *already-imported* `ModuleType` for `@scan_bind` attributes.
- [`SyntheticModule.set_materialization_location`](../../src/melder/crystallizer/synthetic_module.py) (`lines 816–840`) only stores two strings (`_physical_file_path`, `_materialized_directory_path`)—it writes nothing to disk and has zero callers in `src/`.

---

## 2. Complete End-to-End Walkthrough on `C:\repos\payments`

```text
C:\repos\payments\
├── pyproject.toml                  # src-layout project
├── .venv\                          # Python 3.14t + httpx, pydantic, psycopg
├── src\
│   └── payments\
│       ├── __init__.py
│       ├── models.py               # @dataclass ChargeRequest (plain Python, 0 spells)
│       ├── tax_math.py             # def round_cents(...) (plain Python, 0 spells)
│       ├── ports.py                # IPaymentGateway(Protocol)
│       ├── checkout.py             # CheckoutService + RefundService
│       ├── adapters\
│       │   ├── __init__.py
│       │   └── stripe_gateway.py   # StripeGateway
│       └── scripts\
│           └── wipe_staging.py     # DANGER: top-level psycopg.connect() + TRUNCATE!
└── tests\
    └── test_checkout.py
```

### Step 1 — Bijective Path <-> Module Mapping (`WorkspaceEnvironment` — [`10`](./10_INVESTIGATION_workspace_subsystem_scanner_wiring_scaffolder_and_emitter.md))
```python
env = md.WorkspaceEnvironment.from_root(
    project_root="C:/repos/payments",
    source_roots=("src",),          # auto-detected from pyproject.toml if omitted
    venv_path=".venv",              # site-packages excluded from user_source
    exclude_globs=("tests/**", "**/__pycache__/**"),
)
```
- Establishes exact bijection:
  - `"payments"` <-> `src/payments/__init__.py` (`is_package=True`)
  - `"payments.checkout"` <-> `src/payments/checkout.py` (`is_package=False`)
  - Any new module `"payments.pricing"` created later in RAM automatically maps to `src/payments/pricing.py`!

### Step 2 — Two-Phase Safe Ingestion (`WorkspaceScanner` + `WorkspaceScanPlan` — [`10`](./10_INVESTIGATION_workspace_subsystem_scanner_wiring_scaffolder_and_emitter.md))
- **Phase A — `plan = scanner.discover(env)` (Zero Code Execution):**
  1. Reads raw bytes of every `.py` file -> records `scanned_disk_sha256` and original `line_ending` (`"\r\n"` on Windows vs `"\n"`).
  2. Parses AST (`ast.parse`) -> extracts symbol spans (`start_line`, `end_line`, `part_sha256`), `@scan_bind` decorators, absolute + relative (`from .models import ChargeRequest`) import edges (separating runtime edges from `if TYPE_CHECKING:` edges), and external distribution imports (`httpx`, `pydantic`).
  3. **Top-level purity gate:** Flags `payments.scripts.wipe_staging` as `side_effect_module=True` (top-level `psycopg.connect(...)` outside `if __name__ == "__main__":`) so Phase B **quarantines** it instead of executing `TRUNCATE` during scan!
  4. Computes **Tarjan SCC topological load order** (`models`, `tax_math`, `ports` -> `stripe_gateway`, `checkout`).
- **Phase B — `scanner.hydrate(plan, frame_name="payments_prod", spellbook=book)`:**
  1. Enters Frame `"payments_prod"` in `ScopedSysModules` ([`04`](./04_INVESTIGATION_scoped_sys_modules_and_importlib_isolation.md))—Userland `sys.modules` remains untouched.
  2. Hydrates `import_safe` modules in SCC order into `SyntheticModule`s + `ModuleCrystal`s ([`05`](./05_INVESTIGATION_first_class_synthetic_module_spells_and_module_crystal.md)) with `physical_file_path`, `scanned_disk_sha256`, and `line_ending` attached. (For circular SCC groups, publishes member shells into Tier 2 *before* calling `execute_source()` on each.)
  3. Binds every module as a `SpellType.MODULE` spell (`payments.models` and `payments.tax_math` are now versioned even with 0 class spells!).
  4. Binds `@scan_bind` targets via `book.scan(mod)` **and** executes `payments._melder_wiring.register(book)` when present (enabling 100% decorator-free plain-Python domain files!).

### Step 3 — Live Multi-Rift Evolution & Same-Module Concurrency (`05`, `06`, `07`)
Now `conduit = book.conjure(dynamic=True, name="root")` is live:
1. Caller opens Rift `r1` (Tier 3 `ScopedSysModules`):
   - Evolves `models_v2 = models_v1.with_parts(replace={"ChargeRequest": new_dto_code})`.
   - Defines brand-new module `pricing_v1 = SyntheticModule.from_source("payments.pricing", pricing_code)`.
   - Evolves `checkout_v2 = checkout_v1.with_parts(replace={"CheckoutService": new_checkout_code})`.
   - If Rift `r2` concurrently edited `RefundService` inside `payments.checkout`, `StructuralSynthesizer` + `<module_body>` import awareness ([`07`](./07_INVESTIGATION_same_module_concurrency_synthesizer_and_name_collisions.md)) reconciles both disjoint classes cleanly while `ResearchSet._join_locked` catches any true same-class `Divergent join`.
2. External tooling check before promotion: `emitter.export_rift_overlay(r1, scratch_dir, env)` projects `r1`'s overlay to a temp dir so `pytest` and `pyright` run without touching `C:\repos\payments`.
3. Atomic grouped promotion: `conduit.notch_spells([models_v2_id, pricing_v1_id, pricing_policy_id, checkout_v2_id, checkout_svc_v2_id], actor="mark", reason="Add pricing policy", metadata={"pytest": "22 passed"})` ([`06`](./06_INVESTIGATION_grouped_notch_promotion_transactions_and_mediator_forks.md)).

### Step 4 — Drift-Guarded Disk Sync + `_melder_wiring.py` Emission (`WiringGenerator` + `WorkspaceEmitter` — [`10`](./10_INVESTIGATION_workspace_subsystem_scanner_wiring_scaffolder_and_emitter.md))
1. **Pre-Flight 3-Way SHA-256 Drift Guard (Zero Partial Writes):**
   - Re-hashes every tracked file on disk before writing a single byte. If a human edited `src/payments/checkout.py` in PyCharm at `10:05 AM` (`disk_now_sha != scanned_disk_sha256`), `emit_source` aborts upfront with `EmitConflictError` naming `src/payments/checkout.py` instead of clobbering their work!
2. **Deterministic `src/payments/_melder_wiring.py` Generation:**
   - `WiringGenerator` reads active `SpellCrystal` `BindingManifest`s, `ConduitCrystal`s, `ContractCrystal`s, and `ClusterCrystal`s and emits `register(book)` + `conjure_app()` so `PricingPolicy` and `CheckoutService` bindings survive process restarts while domain modules stay pure plain Python.
3. **Diff-Minimal Atomic Commit:**
   - Skips unchanged files (`__init__.py`, `ports.py`, `stripe_gateway.py`) -> **zero `mtime` churn**.
   - Writes updated (`models.py`, `checkout.py`) and created (`pricing.py`, `_melder_wiring.py`) files via `<file>.melder_stage_<ulid>` + `fsync()` + `os.replace(...)` preserving original `\r\n` line endings, unlinks retired modules, and advances `scanned_disk_sha256 = active_sha` for the next cycle!

---

## 3. Step 11 Agent Verification & Escalation Checklist (RAISE to Mark)

1. Verify round-trip idempotency (`Scan -> Evolve -> Emit -> Fresh-Process Re-Scan`): confirm that when `WorkspaceScanner` scans a repo that *already* contains `_melder_wiring.py`, Phase A classifies `_melder_wiring.py` as the Melder wiring manifest (not an arbitrary user module or side-effect module) and Phase B replays `register(book)` without duplicate-bind errors if `@scan_bind` decorators *also* exist on some classes!
2. Check how `MutationResearch.source_drift` (`research_source_drift` in `CodegenCommandSystem`) currently detects disk drift vs `WorkspaceEnvironment`'s 3-way SHA-256 check (`scanned_disk_sha256`, `current_disk_sha256`, `active_memory_sha256`) so the two mechanisms share one source of truth rather than drifting apart.
3. **STOP & RAISE Step 11 to Mark:** Present your round-trip verification findings and confirm Mark's preferred behavior when a repo uses *both* `@scan_bind` decorators on some classes and non-decorated bindings in `_melder_wiring.py`.
