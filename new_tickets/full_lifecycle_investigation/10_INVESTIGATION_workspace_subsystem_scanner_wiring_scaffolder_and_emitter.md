# Investigation 10: `src/melder/workspace/` Subsystem — `WorkspaceEnvironment`, `WorkspaceScanner`, `WiringGenerator`, `ProjectScaffolder`, & `WorkspaceEmitter`

- **Parent Epic:** [`00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md`](./00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md)
- **Verification Step:** Step 8 (Audit `BindingManifest` / `Conduit` / `SpellContract` / `ClusterCrystal` Fidelity & Custody-Flip Rules -> RAISE to Mark)
- **Target Package Home:** `src/melder/workspace/` (Positioned cleanly above `Aether` & `Crystallizer`)
- **Status:** Proposed New Subsystem Specification — Verify Against Codebase & RAISE to Mark

---

## 1. Architectural Boundary: Why `src/melder/workspace/` Keeps `Aether` & `Crystallizer` Clean

Today, Melder has **zero** repository scanner, **zero** DI wiring code generator, **zero** `pyproject.toml` scaffolder, and **zero** `.py` file emitter:
- [`UserSourceCustodyStrategy`](../../src/melder/crystallizer/crystal_analysis/custody/user_source_custody_strategy.py) (`lines 153–282`) only walks imports *after* a `Spell` is already imported and bound.
- [`Scan.scan_module`](../../src/melder/aether/spellbook/bind/scan.py) (`lines 650–676`) refuses packages and only reads an already-imported `ModuleType` carrying `@scan_bind` decorators.
- [`SyntheticModule.set_materialization_location`](../../src/melder/crystallizer/synthetic_module.py) (`lines 816–840`) only sets two strings (`_physical_file_path`, `_materialized_directory_path`) and writes nothing to disk.

Placing **Objects 8–12** together inside a dedicated `src/melder/workspace/` package keeps `aether/` 100% in-memory and `crystallizer/` focused strictly on checkpoints, Formations, external DB meshes, and bytecode bundles.

---

## 2. Object 8: `WorkspaceEnvironment` (`workspace_environment.py`)

- **Lifecycle Owner:** Caller / Host (`Cleanable`, `RLock`).
- **Purpose:** Deterministic bijective mapping between OS paths and canonical Python import names (`src/payments/checkout.py` <-> `"payments.checkout"`, **never** `"src.payments.checkout"`) plus disk-baseline tracking.
- **Owned State & Core Verbs:**
  - `project_root: Path`, `source_roots: Tuple[Path, ...]` (`src/` vs flat, auto-detected from `pyproject.toml` via stdlib `tomllib`), `tests_root: Optional[Path]`, `environment_roots: Tuple[Path, ...]` (`.venv`, `site-packages`, `dist-packages` — reusing `UserSourceCustodyStrategy`'s *"the environment wins"* law), `exclude_globs: Tuple[str, ...]`, `wiring_module_suffix: str = "_melder_wiring"`.
  - `baseline_files: Dict[str, WorkspaceFileBaseline]` — maps `module_name -> (relative_path, scanned_disk_sha256, line_ending: "\n" | "\r\n", is_package: bool)`.
  - `module_for_path(path: Path) -> Tuple[str, bool]` (returns `(canonical_module_name, is_package)`).
  - `path_for_module(module_name: str, *, is_package: bool = False) -> Path` (routes `tests.*` -> `tests/` and `<pkg>.*` -> `src/<pkg>/`; knows `"payments.rules.tax"` requires parent `src/payments/rules/__init__.py`).

---

## 3. Object 9: `WorkspaceScanner` + `WorkspaceScanPlan` (`workspace_scanner.py`)

Why can't a scanner just `os.walk` and call `importlib.import_module()`? Because real repos contain top-level side-effect scripts (`wipe_staging.py` running `psycopg.connect()`, `main.py` running `uvicorn.run()`, `argparse.parse_args()`), relative imports, circular `TYPE_CHECKING` imports, and plain classes with **zero** `@scan_bind` decorators!

### Phase A — `discover(env: WorkspaceEnvironment) -> WorkspaceScanPlan` (Pure `ast.parse` — ZERO User Code Executed!)
1. Reads raw bytes for each `.py` file -> records `scanned_disk_sha256` and `line_ending` (`\r\n` vs `\n` so Windows repos never get whole-file git diffs).
2. Parses `ast.parse(source_text)` to extract:
   - **Symbol inventory:** Top-level classes, functions, `Protocol`s, `@scan_bind` decorators, and constants with `(start_line, end_line, part_sha256)`.
   - **Resolved import DAG:** Normalizes absolute (`from payments.models import ChargeRequest`) and **relative** (`from .models import ChargeRequest`, `from ..shared import Clock`) imports into canonical module edges, separating **runtime edges** from **`if TYPE_CHECKING:` edges** and external distribution roots (`httpx`, `pydantic`).
   - **Top-level purity classifier:** Marks modules containing only imports, `class`/`def`, type aliases, constants/loggers, and `if __name__ == "__main__":` as `import_safe=True`. Flags modules with unguarded arbitrary top-level calls (`connect_db()`, `app.mount(...)`) as `side_effect_module=True` (quarantined from execution in Phase B unless explicitly approved!).
   - **Existing Melder wiring detection:** Detects `<pkg>._melder_wiring` so previously emitted DI bindings round-trip automatically.
3. Computes **Tarjan's Strongly Connected Components (SCC)** topological load order so dependency leaves hydrate first and any true runtime import cycles are grouped explicitly.

### Phase B — `hydrate(plan: WorkspaceScanPlan, *, frame_name: str, spellbook: Spellbook, load_wiring: bool = True) -> HydrationReport`
1. Enters Frame `frame_name` in `ScopedSysModules` ([`04`](./04_INVESTIGATION_scoped_sys_modules_and_importlib_isolation.md))—host Userland `sys.modules` remains untouched.
2. In Tarjan SCC order, constructs `SyntheticModule` + `ModuleCrystal` ([`05`](./05_INVESTIGATION_first_class_synthetic_module_spells_and_module_crystal.md)) for each `import_safe` module (publishing circular SCC member shells into Tier 2 *before* calling `execute_source()` on each).
3. Binds every module into `spellbook` as a `SpellType.MODULE` spell (`payments.models` and `payments.tax_math` are versioned immediately even with `0` class spells!).
4. Binds service classes via **two compatible lanes**: `@scan_bind` targets via `spellbook.scan(mod)` **and** plain decorator-free bindings via `_melder_wiring.register(spellbook)` when present!

---

## 4. Object 10: `WiringGenerator` (`wiring_generator.py`)

### Why `_melder_wiring.py` Is Non-Negotiable
If you build/evolve a graph in RAM (`book.bind(spell=StripeGateway, spellframe=IPaymentGateway, existence=Existence.unique, disposal_method_names=["close"])`, lesser `Conduit`s, `SpellContract`s, `ClusterCrystal`s) and write **only** `SyntheticModule.source_text` out to `.py` files, **100% of your Melder DI wiring evaporates when the process exits**—because `stripe_gateway.py` only defines `class StripeGateway:`!

`WiringGenerator` inspects the Frame's active `PersistenceProfile` (`SpellbookCrystal`s, `SpellCrystal` `BindingManifest`s, `ConduitCrystal`s, `ContractCrystal`s, `ClusterCrystal`s, and `EntrypointSpec`) sorted deterministically by `(module, qualname, binding_hash)` and synthesizes pure Python code:

```python
# Generated deterministically by Melder WiringGenerator for frame 'payments_prod'
import melder as md
import payments.models
import payments.tax_math
from payments.adapters.stripe_gateway import StripeGateway
from payments.checkout import CheckoutService
from payments.ports import IPaymentGateway
from payments.server import HttpServer

def register(book: md.Spellbook) -> None:
    book.bind(spell=payments.models, existence=md.Existence.unique)
    book.bind(spell=payments.tax_math, existence=md.Existence.unique)
    book.bind(
        spell=StripeGateway,
        spellframe=IPaymentGateway,
        existence=md.Existence.unique,
        disposal_method_names=["close"],
    )
    book.bind(spell=CheckoutService, existence=md.Existence.unique)
    book.bind(spell=HttpServer, existence=md.Existence.unique)

def conjure_app(*, dynamic: bool = False, frame_name: str = "payments_prod") -> md.Conduit:
    book = md.Spellbook(aetheric_frame=frame_name)
    register(book)
    return book.conjure(dynamic=dynamic, name="root")
```

- **Payoff:** Domain files (`models.py`, `checkout.py`, `stripe_gateway.py`) stay **100% pure plain Python** (zero forced `@scan_bind` edits!), `python -m payments` or `uvicorn` boots the exact Melder graph via `conjure_app()`, and `WorkspaceScanner` reads `_melder_wiring.py` right back in on the next session!
- **Edge Case to Verify in Step 8:** Classes, functions, modules, and scalar/container value literals (`SpellCodeDigest.VALUE_TARGET_TYPES`) emit cleanly; arbitrary stateful heap instances (`book.bind(spell=open_socket_obj)`) cannot be represented as static Python literals and must raise a clear `NonEmittableBindingError` (or require a factory spell).

---

## 5. Object 11: `ProjectScaffolder` (`project_scaffolder.py`)

Required specifically for **Style 1 (Greenfield RAM -> Brand-New Installable Repo)**:
1. Synthesizes `pyproject.toml` (`requires-python = ">=3.14"`, `[build-system]` for `src/` layout, `dependencies` derived directly from Crystallizer's harvested `distribution_provenance` + `melder>=<version>`, and `[project.scripts]` from `EntrypointSpec.cli_script_name`).
2. Converts auto-created synthetic package shells (`PACKAGE_NAME = '...'` at `synthetic_module.py:1225`) into clean `__init__.py` files while preserving any user-authored `__init__.py` text verbatim.
3. Emits `src/<pkg>/__main__.py` from `EntrypointSpec` (`conduit = conjure_app(); conduit.meld("HttpServer").serve_forever()` wrapped in `try / finally: md.Aether().cleanup()`).
4. Routes `tests.*` modules to `<project_root>/tests/` rather than `src/tests/`.

---

## 6. Object 12: `WorkspaceEmitter` + `EmitReport` (`workspace_emitter.py`) & The Custody-Flip Law

### 6.1 Core Verbs
1. **`plan_emit(frame_name, env) -> EmitPlan`:** Dry-run preview (`create`, `update`, `delete`, `unchanged`, `drifted_conflicts`).
2. **`export_rift_overlay(rift, scratch_dir, env=None) -> ScratchWorkspaceView` (`scratch` mode):**
   - Materializes `Frame` Tier 2 + `Rift` Tier 3 overrides + `_melder_wiring.py` into an isolated temp directory (with reverse `(temp_path, lineno) -> (module_name, lineno)` mapping) so external tools (`pytest`, `pyright`, `mypy`, `ruff`) can validate un-promoted Rift candidates without touching the real repo!
3. **`emit_source(frame_name, env, *, mode="sync_graduate" | "export_mirror", force=False) -> EmitReport` (`sync` mode):**
   - **Pre-flight 3-way SHA-256 check (zero partial writes):** Compares `scanned_disk_sha256` ($H_{\text{base}}$), `current_disk_sha256` ($H_{\text{disk}}$), and `active_memory_sha256` ($H_{\text{mem}}$) across *every* tracked file first. If $H_{\text{disk}} \neq H_{\text{base}}$ and $H_{\text{mem}} \neq H_{\text{disk}}$ (a human edited the file on disk while Melder also edited it in RAM), aborts **before writing a single file** with `EmitConflictError` unless `force=True`!
   - **Diff-minimal atomic swap:** Skips untouched files ($H_{\text{mem}} == H_{\text{base}}$, preserving `mtime`), writes created/updated files using recorded `line_ending` (`\r\n` vs `\n`) to `<file>.melder_stage_<ulid>` + `fsync()` + `os.replace()`, unlinks retired module files, and updates `scanned_disk_sha256 = H_{\text{mem}}`.

### 6.2 Crucial Custody-Flip Hazard to Verify (`"THE LIVE FILE ALWAYS WINS"`)
Look at [`rebuild_absent_user_modules`](../../src/melder/crystallizer/crystal_loader_system/user_world_rebuild.py) (`lines 87–97`):
> `"THE LIVE FILE ALWAYS WINS: a retained module whose recorded backing path still exists is NEVER rebuilt from text"`

When Style 1 starts with pure `SyntheticModule`s (`custody_mode="source"`, `physical_file_path=None`) and emits them out to `C:\repos\payments\src\payments\*.py`:
- **`mode="export_mirror"` (Read-Only Snapshot Export):** Writes files to a target export directory **without** attaching `physical_file_path` to the live Frame's `ModuleCrystal`s—runtime memory remains canonical truth.
- **`mode="sync_graduate"` (Workspace Sync / Graduation):** Attaches `physical_file_path` and stamps `scanned_disk_sha256 = active_sha` atomically so Crystallizer and `WorkspaceEnvironment` recognize the repo files as matching baseline without false drift errors!

---

## 7. Step 8 Agent Verification & Escalation Checklist (RAISE to Mark)

1. Inspect every field of `BindingManifest` (`src/melder/aether/spellbook/bind/`), `ConduitCrystal`, `ContractCrystal`, and `ClusterCrystal` (`src/melder/crystallizer/crystals/`) to prove 100% lossless `_melder_wiring.py` generation—especially checking lesser `Conduit` hierarchies, `SpellMap`s, `SpellSpace` scoping, `ManagedSpellMode` (`limit`, `timeout_seconds`, `reset_methods`), and `ClusterCrystal` topologies!
2. Verify Windows held-file-handle / `os.replace` patterns already used in `CrystallizerCache.store_cached_item` (`crystallizer_cache.py:168-175`).
3. **STOP & RAISE Step 8 to Mark:** Present your `WiringGenerator` completeness audit (including any non-emittable live-instance edge cases) and confirm Mark's rulings on `src/melder/workspace/`, `_melder_wiring.py` vs `@scan_bind`, and `export_mirror` vs `sync_graduate` custody semantics.
