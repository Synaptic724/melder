# Investigation 04: 3-Tier `ScopedSysModules` (`Rift -> Frame -> Userland`) & `ScopedModuleFinder` on `Python 3.14t`

- **Parent Epic:** [`00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md`](./00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md)
- **Verification Step:** Step 3 (Audit `importlib` Hooks, Thread Scope Propagation & C-Extension Boundaries -> RAISE to Mark)
- **Target Package Home:** `src/melder/aether/module_scope/` (Owned by `Aether`)
- **Status:** Empirically Prototyped on `Python 3.14.7t` (`GIL=False`) — Requires Full Codebase Verification & Owner Ruling

---

## 1. Why Module Scope Isolation Is Foundational to Everything Else

Every Python `ModuleType` in `sys.modules` is a **mutable singleton**. Today (`melder 0.2.8316`), [`SyntheticModule`](../../src/melder/crystallizer/synthetic_module.py) (`lines 325–328`, `1170–1350`) publishes directly into Python's single process-global `sys.modules` dictionary and registers in a single class-global `_registered_modules_by_name` dictionary.

Without localizing `sys.modules` per `AethericFrame` and per `Rift`:
1. **Cross-Rift & Cross-Frame Clobbering on `3.14t`:** Two Rifts attached to `"payments_prod"` cannot simultaneously test two candidate rewrites of `"payments.checkout"`—whoever calls `publish_to_sys_modules()` second overwrites the first, and any lazy `import payments.checkout` inside live `"payments_prod"` traffic pulls in an unverified Rift draft!
2. **`_v1`, `_v2`, `_v3` Module Name Sprawl:** Because [`CodegenCommandSystem.materialize_codegen`](../../src/melder/nexus/rift/command_system/codegen_command_system.py) (`lines 1112–1116`) refuses any `module_name in sys.modules`, callers are forced to mint `payments.checkout_v1`, `payments.checkout_v2`, breaking normal `from payments.checkout import CheckoutService` across sibling modules and making clean `.py` file emission impossible without rewriting imports.
3. **Why We Cannot Simply Bypass `sys.modules`:** Standard Python machinery and third-party libraries (`@dataclass`, `pydantic.BaseModel`, `typing.get_type_hints()`, `annotationlib`, `inspect`, `traceback`, `copy.deepcopy`) explicitly execute `sys.modules.get(cls.__module__)`. If synthetic modules are omitted from `sys.modules`, ordinary Python libraries break immediately.

---

## 2. Architecture: 3-Tier `ScopedSysModules(dict)` + `ScopedModuleFinder`

Install one `dict` subclass (`ScopedSysModules`) at `sys.modules` during `Aether()` substrate boot, paired with one `ScopedModuleFinder` on `sys.meta_path`, routed by a lightweight `contextvars.ContextVar[Optional[Tuple[str, Optional[str]]]]` (`(frame_name, rift_id)`):

```mermaid
flowchart TD
    Imp["Python import / sys.modules[name] / sys.modules.get(name)"] --> Scope{"Active ContextVar Scope?"}
    Scope -->|"None (Userland)"| T1["Tier 1: Base Userland Dict (_orig_sys_modules)\nOS scripts, stdlib, installed PyPI wheels, C extensions"]
    Scope -->|"(frame_name, None)"| T2["Tier 2: Frame World Map (_frames[frame_name])\nImmutable CoW dict of active SyntheticModules for this Frame"]
    Scope -->|"(frame_name, rift_id)"| T3["Tier 3: Rift Overlay Map (_rifts[(frame_name, rift_id)])\nImmutable CoW dict of Rift drafts + _WHITEOUT + Shadow Packages"]
    T3 -->|"Value is _WHITEOUT"| Miss["Return Miss -> ScopedModuleFinder loads Tier 3 candidate"]
    T3 -->|"Key not in Tier 3"| T2
    T2 -->|"Key not in Tier 2"| T1
```

### Concrete Step-by-Step `payments` Example
1. `"payments_prod"` (Tier 2) holds committed `payments`, `payments.models` (`v1`), and `payments.checkout` (`v1`). Meanwhile in Userland (`scope = None`), `'payments' in sys.modules` is **`False`**—Userland stays 100% clean!
2. `rift_a` (`scope = ("payments_prod", "rift_a")`) drafts `payments.checkout` (`v2_stripe_retry`), while `rift_b` (`scope = ("payments_prod", "rift_b")`) simultaneously drafts `payments.checkout` (`v2_paypal_fallback`) on another `3.14t` OS thread.
3. Inside `rift_a`, `from payments.models import ChargeRequest` misses Tier 3 -> **falls through cleanly to Tier 2's `payments.models` (`v1`)**, while `import payments.checkout` resolves **Tier 3's `v2_stripe_retry`** and `import httpx` falls through to **Tier 1 Userland**!
4. If `rift_b` is discarded (`nexus.remove_rift(rift_b.id)`), dropping `_rifts[("payments_prod", "rift_b")]` frees its entire draft overlay instantly in $O(1)$ with zero residue anywhere.

---

## 3. Five Non-Obvious CPython & `3.14t` Invariants (Empirically Proven in Probe 5 — See `12`)

Testing `ScopedSysModules` across 16 concurrent free-threaded workers (`3,200` barrier-synchronized imports, `GIL=False`) surfaced **five mandatory invariants** that the implementation must obey:

### Invariant 1 — Never Insert Unexecuted Modules into `ScopedSysModules` Before `create_module` / Execution
- **Why:** `importlib._bootstrap._find_and_load(name)` checks `sys.modules.get(name)` *before* consulting `sys.meta_path`. If an unexecuted `SyntheticModule` is placed into `ScopedSysModules` at registration time, `importlib` treats it as an already-loaded module cache hit and **skips `exec_module` completely**, leaving all classes/functions undefined!
- **Rule:** Unexecuted `SyntheticModule` specs register in `ScopedModuleFinder`'s pending `(scope, module_name)` table first, and enter `ScopedSysModules` only inside `Loader.create_module` / `execute_source` / `execute_bytecode`.

### Invariant 2 — OverlayFS `_WHITEOUT` Sentinel Required in Tier 3 (`Rift`)
- **Why:** Suppose `"payments_prod"` (Tier 2) already has `payments.checkout` (`v1`) loaded in `_frames["payments_prod"]`. Now `rift_a` (Tier 3) registers an unexecuted `payments.checkout` (`v2`) in `ScopedModuleFinder` for lazy `import`. If `_rifts[("payments_prod", "rift_a")]` simply lacks `"payments.checkout"`, `sys.modules.get("payments.checkout")` misses Tier 3, **falls through to Tier 2's `v1`**, sees a cache hit, and never runs `ScopedModuleFinder` for `v2`!
- **Rule:** Registering (or unpublishing/retiring) `"payments.checkout"` in Tier 3 writes `_WHITEOUT` into `_rifts[(frame, rift)]["payments.checkout"]`. `_resolve_read` treats `_WHITEOUT` as `(False, None)` (stopping fallthrough to Tier 2!), forcing `importlib` into `ScopedModuleFinder` until `v2` executes and overwrites `_WHITEOUT`.

### Invariant 3 — Shadow Parent Package Shells Prevent Rift-to-Frame Attribute Leaks
- **Why:** In [`SyntheticModule._attach_to_parent_package`](../../src/melder/crystallizer/synthetic_module.py) (`lines 866–891`), loading submodule `"payments.checkout"` fetches `parent = sys.modules.get("payments")` and executes `setattr(parent, "checkout", self)`. If `"payments"` lives in Tier 2 (`Frame`) and `rift_a` loads `"payments.checkout"` (`v2`) in Tier 3, `setattr` mutates **the live Frame's `payments.checkout` attribute**!
- **Rule:** Whenever Tier 3 loads or attaches a child module whose parent package currently resolves from Tier 2, `ScopedSysModules` auto-wraps Tier 2's parent package in a lightweight Tier 3 **Shadow Package Shell** (`__getattr__` delegating untouched sibling attributes like `payments.models` to Tier 2's package, while writes like `payments.checkout = v2` stay local to Tier 3!).

### Invariant 4 — Lazy Imports Inside Melded Object Methods Called From Userland (`__melder_scope__`)
- **Why:** Suppose Userland code (`ContextVar` scope is `None`!) runs:
  ```python
  svc = root_conduit.meld("CheckoutService")
  svc.process(req)  # Inside process(): `from payments.tax_math import round_cents`
  ```
  At the moment `svc.process(req)` hits that lazy `import`, `scope_var.get()` is `None`! Without a fallback, `from payments.tax_math import round_cents` looks only in Tier 1 Userland and raises `ModuleNotFoundError: No module named 'payments'`!
- **Rule (Verified on `3.14.7t`):** Every `SyntheticModule` stamps `"__melder_scope__": (frame_name, rift_id_or_None)` into `mod.__dict__` (updated to `(frame_name, None)` when promoted from Rift to Frame). A 6-line `builtins.__import__` wrapper checks: when `scope_var.get() is None` and caller `globals` contains `"__melder_scope__"`, temporarily set `scope_var` to `globals["__melder_scope__"]` for that import call.

### Invariant 5 — Lock-Free `3.14t` Reads + Syncing C-API `PyImport_GetModuleDict()` + The `_pickle.c` Nuance
- **Lock-free read path:** `_frames[frame_name]` and `_rifts[(frame_name, rift_id)]` store **immutable copy-on-write `dict` snapshots** replaced atomically under a write lock (`_wlock`). Hot-path reads (`__getitem__`, `get`, `__contains__`) acquire **zero locks** across free-threaded `3.14t` cores.
- **Keeping C extensions happy on Userland imports:** When stdlib, PyPI wheels (`pydantic_core`, `httpx`), or C extensions (`sqlite3`) are imported *for the first time while inside a Frame/Rift scope*, `__setitem__` routes **only** `isinstance(mod, SyntheticModule)` to Tier 2/Tier 3. All non-synthetic modules write through to **both** `_orig_sys_modules` (which CPython's C-level `PyImport_GetModuleDict()` / `interp->imports.modules` points to!) and `super().__setitem__`.
- **Exact C `_pickle.c` Exception (Empirically Found in Probe 5):** While `sqlite3`, `json`, `copy.deepcopy`, and pure-Python `pickle._dumps` work 100%, CPython's C accelerator `Modules/_pickle.c` (`pickle.dumps(synthetic_instance)`) calls `PyImport_GetModuleDict()` in C directly to look up `cls.__module__`, raising `KeyError` because synthetic modules intentionally live out of `_orig_sys_modules`!
  - *Mitigation options if `pickle` support is desired:* Register a `copyreg` dispatch reducer for classes defined in `SyntheticModule`, **or** register a collision-free physical alias (`_melder_phys.<module_id>.payments.models`) in `_orig_sys_modules` (compare the physical/logical split explored in early design notes).

---

## 4. Proposed Public / Internal Surface of `ScopedSysModules`

- **Location:** `src/melder/aether/module_scope/scoped_sys_modules.py` + `scoped_module_finder.py`
- **Owner:** Installed once by `Aether()` singleton (`Cleanable` teardown restores `_orig_sys_modules` and removes finder when `Aether` cleans in tests).
- **Core Verbs:**
  - `enter_scope(frame_name: str, rift_id: Optional[str] = None) -> ContextManager[None]`
  - `register_pending_module(scope: Tuple[str, Optional[str]], module: SyntheticModule) -> None` (places `_WHITEOUT` if shadowing lower tier)
  - `publish_executed_module(scope: Tuple[str, Optional[str]], module: SyntheticModule) -> None` (materializes shadow parent shells if needed)
  - `promote_modules_to_frame(frame_name: str, modules: Sequence[SyntheticModule], rift_id_to_clear: Optional[str] = None) -> Callable[[], None]` (returns exact reverse-rollback closure for `TransactionSession`!)
  - `clear_rift_scope(frame_name: str, rift_id: str) -> None`
  - `clear_frame_scope(frame_name: str) -> None`

---

## 5. Step 3 Agent Verification & Escalation Checklist (RAISE to Mark)

1. **Audit every thread-spawning boundary in `src/melder/`:**
   - Grep `Thread(`, `ThreadPoolExecutor`, and worker pools across `src/melder/aether/` (`PhaseScheduler`, `Conduit`, `ManagedSpellMode` background tasks if any) and `src/melder/nexus/` (`Workstation`, `CodegenSystem`). Because Python `ContextVar`s start empty on newly spawned OS threads unless `contextvars.copy_context().run(...)` is used, list every exact file/line that needs scope propagation!
2. **Audit existing `SyntheticModule` tests & `Aether.cleanup()` test isolation:**
   - Check `tests/` for existing `SyntheticModule` tests and `Aether().cleanup()` teardown order to verify that installing `ScopedSysModules` at `Aether()` boot and restoring `sys.modules` on `Aether.cleanup()` breaks zero existing tests.
3. **Check `pydantic` (if installed in `.venv_new`) or `annotationlib` (Python 3.14 PEP 649) forward-ref resolution** inside `ScopedSysModules` across two sibling synthetic modules (`payments.models` <-> `payments.checkout`).
4. **STOP & RAISE Step 3 to Mark:**
   - Report your thread-boundary audit and `3.14t` checks, and ask Mark:
     - Does he want `pickle.dumps()` supported on instances of `SyntheticModule` classes (via `copyreg` / `_orig_sys_modules` physical alias), or is `pickle` explicitly out-of-scope for synthetic runtime classes?
     - When a Rift promotes `payments.checkout@v2` into Tier 2 (`Frame`), should `"payments.checkout"` automatically clear from that Rift's Tier 3 overlay (so the Rift seamlessly reads the newly promoted Tier 2 module on its next turn)?
