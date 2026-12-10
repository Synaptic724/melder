# Exploratory Style 1: Greenfield In-Memory Build (`0` Files on Disk) -> Live Running World -> Scratch External Tooling -> Sealed Formation or Brand-New Project Scaffold

- **Parent Epic:** [`00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md`](./00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md)
- **Verification Step:** Step 10 (End-to-End Synthesis Check After Subsystem Verifications `04`–`11`)
- **Status:** Proposed Investigation Walkthrough — Verify Against Codebase & RAISE to Mark

---

## 1. What Style 1 Is & Why We Explored It

In **Exploratory Style 1**, development starts at `t = 0` inside a live `Python 3.14t` process with **zero application files on disk**. A caller (human developer, CLI, or external actor system such as `MelderOps` driving `Nexus` -> `Rift` rooms or Melder's Python API directly) constructs a complete, multi-package, third-party-library-backed application **purely in RAM**, runs and evolves it live across multiple versions, validates candidates both in-process and with external OS tools (`pyright`, `mypy`, `ruff`, `pytest`), and then exits through either (or both!) of two paths:

- **Exit Path 1A — Pure Runtime / Sealed Formation Custody (Zero `.py` Repo Ever):**
  Store the Frame + `ModuleCrystal`s + `SpellCrystal`s + `EntrypointSpec` as a named Formation via `AssetManagementSystem.store_formation` + `ExternalPersistenceManager` (Postgres/S3/SQLite), and boot worker pods directly via `CrystallizerBootstrap` + `EntrypointSpec` (`python -m melder run --profile payments_prod`).
- **Exit Path 1B — Materialize a Brand-New, Idiomatic, Installable Python Repository on Disk:**
  Emit a complete standalone project (`pyproject.toml`, `src/payments/__init__.py`, domain/adapter modules, generated `_melder_wiring.py`, `src/payments/__main__.py`, and `tests/test_checkout.py`) ready for `git init`, `uv sync` / `pip install -e .`, `pytest`, and human IDE editing.

---

## 2. Concrete Running Domain (`payments`)

Across Styles 1, 2, and 3, we trace one realistic multi-package application so every component's exact role is concrete:
- `payments` (root package)
- `payments.models` (`@dataclass class ChargeRequest: amount_cents: int; currency: str` + `@dataclass class ChargeReceipt` — **pure per-request data DTOs, 0 service spells**)
- `payments.tax_math` (`def round_cents(val: Decimal) -> int`, `def calc_vat(...)` — **pure stateless module helpers, 0 service spells**)
- `payments.ports` (`@runtime_checkable class IPaymentGateway(Protocol): def charge(self, req: ChargeRequest) -> ChargeReceipt: ...`)
- `payments.adapters.stripe_gateway` (`class StripeGateway` wrapping `httpx.Client` + `pydantic`, implementing `IPaymentGateway`, requiring `disposal_method_names=["close"]`)
- `payments.checkout` (`class CheckoutService(gateway: IPaymentGateway)`, importing `ChargeRequest` from `payments.models` and `round_cents` from `payments.tax_math`)
- `payments.server` (`class HttpServer(checkout: CheckoutService)` with `def serve_forever(self) -> None`)
- `tests.test_checkout` (unit/integration tests swapping `IPaymentGateway -> FakePaymentGateway`)

---

## 3. Step-by-Step Walkthrough & Exact Walls Hit in `melder 0.2.8316`

### Stage 1 — Host / Room Bootstrap & Environment Discovery
1. **What happens today if a caller enters a `CodegenRiftSpace` with zero objects (verified in hands-on walk):**
   - **Wall 1A (Frame creation hidden from room):** `CommandSystem` exposes `get_nexus_frame` and `link_frame`, while `create_nexus_frame` lives on `Rift` (`src/melder/nexus/rift/rift.py:1341-1383`) which is excluded from room globals (`codegen_room_objects_strategy.py:120-124`). Without an attached frame projection, `CodegenSystem` defaults to `safe` lockdown (`codegen_system.py:503-515`) where imports are denied. So the Host must initialize the empty dynamic/AI-native `AethericFrame("payments_prod")`, root `Conduit("root", dynamic=True)`, ACLs, `Crystallizer`, and `MutationResearch`.
   - **Wall 1B (`import melder` blocked in `permissive`):** Under `permissive` codegen ACLs (`stdlib_import_sets.py:52-96`), `import subprocess` succeeds while `import melder` is rejected! (Tracked in [`08`](./08_INVESTIGATION_nexus_rooms_command_parity_provenance_and_libraries.md) and [`12`](./12_EMPIRICAL_PROBE_SUITE_python_314t_findings_and_repro_harness.md)).

### Stage 2 — Authoring Dotted Package Trees & `Protocol`s in Pure RAM
1. **Where `0.2.8316` helps vs. breaks:**
   - **Already built:** `SyntheticModule.create_package_shell` (`synthetic_module.py:1200-1308`) auto-synthesizes missing parent package shells (`payments`, `payments.adapters` with `is_package=True`) so dotted imports and circular `TYPE_CHECKING` imports work. And `ProtocolCrafter.craft_protocol_code` (`protocol_crafter.py:57-86`) generates `@runtime_checkable Protocol` source strings in memory!
   - **Wall 2A (`sys.modules` & `_registered_modules_by_name` collision):** `SyntheticModule` publishes directly into global `sys.modules` and one global `_registered_modules_by_name` dict. Parallel Rifts authoring `payments.checkout` overwrite each other on `3.14t` -> **Requires `ScopedSysModules` + `ScopedModuleFinder` (`04`)**.
   - **Wall 2B (Inline `execute_codegen` classes land in `builtins`):** Defining `class StripeGateway` inline in `execute_codegen` sets `__module__ == "builtins"`, causing `SpellCrystal` to record `root_module_kind = "unknown"` with **zero source retained**! Every runtime class must live inside a `SyntheticModule` -> **Requires public first-class `SyntheticModule` in `aether/spellbook` (`05`)**.
   - **Wall 2C (`materialize_codegen` is write-once):** `CodegenCommandSystem.materialize_codegen` (`codegen_command_system.py:1112`) refuses any `module_name` already in `sys.modules`, forcing ugly `payments.checkout_v1`, `payments.checkout_v2` names that break `from payments.checkout import ...` across sibling modules -> **Solved by copy-on-write `SyntheticModule` versions (`05`) + `ScopedSysModules` (`04`)**.
   - **Wall 2D (`ProtocolCrafter` file-only bounded updates):** Adding an in-memory `SyntheticModule` target helper on `ProtocolCrafter` (`08`) lets callers maintain `payments.ports` cleanly in RAM.

### Stage 3 — Binding Foundation DTO/Helper Modules, Library Adapters, Services & `EntrypointSpec`
1. **Wall 3A (0-Spell DTO & helper files are invisible):** `payments.models` and `payments.tax_math` contain no DI service classes. Today `Bind._bind_logic` (`bind.py:729`) rejects `ModuleType`, and `SpellCodeDigest` (`spell_code_digest.py:70-71`) ignores imported helpers/DTOs. Fixing a bug in `tax_math.round_cents` moves **zero** `spell_id`s! -> **Solved by binding `payments.models` and `payments.tax_math` as `SpellType.MODULE` spells (`05`) backed by `ModuleCrystal`s (`05`)**.
2. **Wall 3B (3rd-party library adapter & `Conduit.bind` disposal parity):** `StripeGateway` wraps `httpx.Client` inside an adapter class implementing `IPaymentGateway` (`Bind` at `bind.py:691-701` already supports inherited MRO callables for `disposal_method_names`, though dunder `__exit__` is excluded and `Conduit.bind` currently omits the `disposal_method_names` kwarg that `Spellbook.bind` accepts; see [`08`](./08_INVESTIGATION_nexus_rooms_command_parity_provenance_and_libraries.md)), while `SitePackageCustodyStrategy` automatically records `{"httpx": "0.28.1", "pydantic": "2.11.0"}` in `distribution_provenance`!
3. **Wall 3C (Boot entrypoint):** Caller registers `EntrypointSpec(frame_name="payments_prod", conduit_name="root", target_key="HttpServer", callable_name="serve_forever", cli_script_name="payments-api")` ([`11`](./11_INVESTIGATION_bytecode_packaging_entrypoint_spec_and_debug_symbols.md)).

### Stage 4 — Pre-Promotion Verification (In-Process + Ephemeral Disk Scratch for External Tools)
1. **In-process Rift testing:** See Fork 3 in [`06`](./06_INVESTIGATION_grouped_notch_promotion_transactions_and_mediator_forks.md) for testing candidate `v2` modules/classes inside the Rift's Tier 3 `ScopedSysModules` (plain Python instantiation or ephemeral sandbox Frame) without slowing down `meld()`'s C-slot fast-door.
2. **External CLI tool verification (`pyright`, `mypy`, `ruff`, `pytest`):** External OS processes cannot read Python's RAM. Calling `WorkspaceEmitter.emit_scratch(rift)` ([`10`](./10_INVESTIGATION_workspace_subsystem_scanner_wiring_scaffolder_and_emitter.md)) writes `"payments_prod"` + the Rift's Tier 3 overlay + `_melder_wiring.py` into a disposable temp folder, maps tool diagnostics `(temp_path, line)` back to `(module_name, line)`, and deletes the temp folder on exit—allowing external tools to stamp `metadata={"pyright": "0 errors", "pytest": "14 passed"}` onto the staged spells!

### Stage 5 — Atomic Grouped Promotion (`PROMOTE_GROUP`) & Output Selection
1. `conduit.notch_spells([models_v2, tax_math_v2, stripe_gw_v2, checkout_v2], actor=..., reason=..., metadata=...)` ([`06`](./06_INVESTIGATION_grouped_notch_promotion_transactions_and_mediator_forks.md)) promotes modules and co-dependent services atomically in `<1ms` inside one `TransactionMediator` gate window.
2. **Exit Path 1A (Stay Repo-Less):** `crystallizer.store_formation("payments_prod", "v1_0_0")` seals `ModuleCrystal`s + `SpellCrystal`s (with `spell.metadata` preserved!) + `EntrypointCrystal`. Pods boot via `CrystallizerBootstrap` + `EntrypointSpec`.
3. **Exit Path 1B (Scaffold Brand-New Installable Repo):**
   - `ProjectScaffolder` ([`10`](./10_INVESTIGATION_workspace_subsystem_scanner_wiring_scaffolder_and_emitter.md)) generates `pyproject.toml` (deriving `dependencies` directly from `distribution_provenance` + `melder`, and `[project.scripts]` from `EntrypointSpec`), routes `payments.*` -> `src/payments/` and `tests.*` -> `tests/`, and converts auto-created `PACKAGE_NAME = '...'` package shells (`synthetic_module.py:1225`) into clean `__init__.py` files.
   - `WiringGenerator` ([`10`](./10_INVESTIGATION_workspace_subsystem_scanner_wiring_scaffolder_and_emitter.md)) emits `src/payments/_melder_wiring.py` (`register(book)` + `conjure_app()`) and `src/payments/__main__.py` so all domain files stay 100% pure Python while `python -m payments` boots the exact Melder DI graph!
   - `WorkspaceEmitter.emit_sync` ([`10`](./10_INVESTIGATION_workspace_subsystem_scanner_wiring_scaffolder_and_emitter.md)) writes all files atomically via `.tmp` + `fsync` + `os.replace`.

---

## 4. Step 10 Agent Verification & Escalation Checklist (RAISE to Mark)

1. Trace every step of Stages 1–5 above against the live codebase and your verified findings from Steps 1–9.
2. Specifically check whether **Exit Path 1B** leaves any custody-flip surprise if the **same** live Python process continues running after emitting `src/payments/*.py` to disk (see `"THE LIVE FILE ALWAYS WINS"` in `user_world_rebuild.py:87-97` and [`10`](./10_INVESTIGATION_workspace_subsystem_scanner_wiring_scaffolder_and_emitter.md) — confirm whether emitting in *"Export Mirror"* mode keeps synthetic custody canonical in the current process vs *"Graduate to Workspace"* mode).
3. **STOP & RAISE Step 10 to Mark:** Confirm whether any glue step in Style 1 remains underspecified and get Mark's sign-off on Style 1's end-to-end flow.
