# Investigation: Scoped `sys.modules` Overlay (`Rift -> Frame -> Userland`) for Plain-Python Agent Workflows

- **Type:** Investigation / Architecture Spike
- **Status:** Proposed
- **Target Runtime:** Python 3.14+ free-threading (`3.14t`) · Melder (`Aether` / `Nexus` / `Crystallizer`) + `MelderOps`

> [!IMPORTANT]
> **Design North Star — Keep Agent Work Plain Python:** Agents should only need to write ordinary Python (`import`, `from pkg.sub import X`, `@dataclass`, third-party libraries) and make straightforward Melder calls (`SyntheticModule`, `Spellbook`, `Conduit`). Multi-agent coordination and change-packet orchestration belong in the external agent communication layer (`MelderOps`), **not** by turning Melder into a second Git.

---

## 1. Why This Investigation Is Important

Right now, Python's `sys.modules` is a **single process-wide, stateful dictionary**. That creates a fundamental tension when agents build and evolve applications in memory:

1. **Userland Pollution & Cross-World Collisions:**
   Publishing a [`SyntheticModule`](../src/melder/crystallizer/synthetic_module.py) puts it directly into global `sys.modules`. Two `AethericFrame` worlds—or two agents working in separate `Rift` rooms on the same frame—cannot both work on `app.orders` without overwriting each other's live module singleton or leaking synthetic state into Userland.
2. **Awkward Agent Ergonomics (`_v1`, `_v2` Module Sprawl):**
   Because [`CodegenCommandSystem.materialize_codegen`](../src/melder/nexus/rift/command_system/codegen_command_system.py) refuses any module name already present in `sys.modules`, agents iterating on code are forced to invent artificial module names (`orders_v1`, `orders_v2`), breaking normal relative/package imports across sibling modules and making later OS file export messy.
3. **Homeless Inline Codegen Classes:**
   Classes defined directly inside `execute_codegen` without a module home default to `__module__ == "builtins"`, causing [`SpellCrystal`](../src/melder/crystallizer/crystals/spell_crystal.py) to classify them as `"unknown"` with no retained source for `Crystallizer` or `MutationResearch`.
4. **Why Bypassing `sys.modules` Completely Fails:**
   Standard Python machinery and libraries (`@dataclass`, `pydantic.BaseModel`, `typing.get_type_hints()`, `inspect`, `traceback`) explicitly look up `sys.modules.get(cls.__module__)`. If synthetic modules are hidden from `sys.modules`, ordinary Python libraries break.

If we instead **extend and patch `sys.modules` once at the substrate level** so each Frame and Rift sees its own **virtual relative module root** (like an in-memory symlink / overlay mount) while Userland sees only Userland:
- Agents write **100% standard Python imports** (`from app.models import Order`) with zero Melder-specific import syntax.
- Multiple agents in separate Rifts can draft and test multi-module change packets concurrently on `3.14t` without colliding.
- Userland remains completely clean and unaffected.
- Exporting a Frame's synthetic modules to Userland `.py` files later requires **zero import rewriting**.

---

## 2. Core Concept: 3-Tier `ScopedSysModules` ("In-Memory Symlink" per Scope)

Install a `dict` subclass (`ScopedSysModules`) on `sys.modules` routed by a lightweight `contextvars.ContextVar` (`(frame_name, rift_id)`):

```mermaid
flowchart TD
    ImportCall["Python import / sys.modules lookup"] --> CheckScope{"Active ContextVar Scope?"}
    CheckScope -->|"None (Userland)"| Tier1["Tier 1: Userland Base Dict (OS files, stdlib, PyPI)"]
    CheckScope -->|"(frame, None)"| Tier2["Tier 2: Frame Module Table"]
    CheckScope -->|"(frame, rift_id)"| Tier3["Tier 3: Rift Overlay Table"]
    Tier3 -->|"Miss (fallthrough)"| Tier2
    Tier2 -->|"Miss (fallthrough)"| Tier1
```

### How Each Layer Behaves
- **Tier 1 — Userland (`scope = None`):**
  Reads and writes hit the original base `sys.modules` dictionary directly. Stdlib, installed PyPI libraries, and C extensions always load into Tier 1 regardless of which scope imported them first, ensuring Userland stays Userland.
- **Tier 2 — Frame World (`scope = (frame_name, None)`):**
  Holds the committed `SyntheticModule` map for one `AethericFrame`. Separate frames can define identical package trees (`app.orders`, `app.db`) with completely isolated module state.
- **Tier 3 — Rift Overlay (`scope = (frame_name, rift_id)`):**
  Gives an agent room a private copy-on-write module overlay above its target Frame. Reads fall through `Tier 3 -> Tier 2 -> Tier 1`. Creating or editing `SyntheticModule`s inside the Rift writes to Tier 3 until the agent (coordinated by the external agent/communication layer) promotes the packet of modules into Tier 2—or drops the Rift cleanly on abort.

---

## 3. Initial Empirical Prototype (Verified on Python 3.14.7t)

A minimal prototype was executed against **Python 3.14.7 free-threading (`MSC v.1944 64-bit`)** and confirmed:
- `import pkg.sub`, `from pkg.sub import Class`, and `importlib.import_module()` route through `dict` subclass overrides (`__getitem__`, `get`, `__contains__`, `__setitem__`, `pop`, `__delitem__`) in CPython 3.14's frozen `importlib._bootstrap`.
- `@dataclass` and `from __future__ import annotations` + `typing.get_type_hints()` succeed inside isolated worlds.
- Concurrent `3.14t` threads with distinct `ContextVar` scopes resolve different `SyntheticModule` instances under the same module name (`"app.calc"`) simultaneously without race interference, while `'app' in sys.modules` remains `False` in Userland.
- Stamping `"__melder_scope__"` into `SyntheticModule.__dict__` paired with a thin `builtins.__import__` fallback allows **lazy imports inside methods** of melded objects to resolve their owning Frame's modules even when invoked directly from Userland (`scope = None`).

---

## 4. Open Questions & Technical Risks to Investigate

> [!WARNING]
> Replacing `sys.modules` touches CPython's import internals and C-extension assumptions. The spike must prove out the five boundaries below before kernel adoption.

1. **C-API `PyImport_GetModuleDict()` Synchronization:**
   CPython caches the original `sys.modules` pointer in `PyInterpreterState` (`interp->imports.modules`), and some C/Rust extensions (`sqlite3`, `pydantic_core`, `_pickle`) read either that C dict or the `PyDictObject` struct directly via `PyDict_GetItemWithError`.
   - *Hypothesis to verify:* Routing **only** `SyntheticModule` instances to Tier 2 / Tier 3 while writing all non-synthetic imports through to **both** `_orig_sys_modules` and `super().__setitem__` keeps C extensions 100% compatible.
2. **Copy-on-Write Parent Package Shells (`pkg.sub` Attachment):**
   In [`SyntheticModule._attach_to_parent_package`](../src/melder/crystallizer/synthetic_module.py), `setattr(parent_module, child_name, self)` mutates the parent package attribute. If `app` lives in Tier 2 (`Frame`) and a Rift overrides `app.orders` in Tier 3, `app` must get a shallow Tier 3 shadow package shell so Tier 2's `app.orders` attribute is never mutated prematurely.
3. **Packet Promotion & Top-Level Import Bindings Across Sibling Modules:**
   If `app.service` did `from app.helpers import TAX` at import time in Tier 2, and a Rift updates `app.helpers` in Tier 3, promoting the packet needs a clean rule (via dependency edges) for refreshing or re-executing affected sibling synthetic modules so stale top-level references don't linger silently.
4. **Lock-Free Read Path Under Free-Threading (`3.14t`):**
   Verify that storing each scope's `{module_name: SyntheticModule}` table as an immutable copy-on-write dictionary swapped under a write lock keeps hot-path `import` lookups lock-free under heavy multi-threaded load.
5. **`Crystallizer` Custody, `SpellIndex` Parked Versions, and OS Symlink/Export Projection:**
   Verify how Tier 2 retains parked `SyntheticModule` revisions alongside the active revision for `notch_spell` rollback and `load_checkpoint`, and how a Frame's module table projects 1-to-1 out to a relative directory tree (or bytecode bundle) on disk.

---

## 5. Proposed Investigation Deliverables

1. **Standalone Stress Harness (`3.14t`):** Exercise `ScopedSysModules` against `pydantic`, `dataclasses`, `pickle`, `inspect.getsource`, `linecache`, circular synthetic imports, failed-import rollback, and 16-thread concurrent Rift overlays.
2. **Agent Ergonomics Sketch:** Confirm the minimal public `SyntheticModule` + packet-promotion workflow (~5 lines of plain Python) from inside a `CodegenRiftSpace`.
3. **Go / No-Go Findings Note:** Document any C-extension or `importlib` edge cases discovered and decide exact ownership between `Aether`, `Nexus` (`Rift`), and `Crystallizer`.
