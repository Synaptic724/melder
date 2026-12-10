# Investigation Findings: Empirical Verification of Runtime Codegen, `ScopedSysModules`, Collisions, and Bytecode Assumptions

- **Type:** Investigation Findings Report
- **Status:** Verified on Live Runtime (Read-Only Probe Suite — No Kernel Edits)
- **Companion Proposal:** [`investigation_scoped_sys_modules.md`](./investigation_scoped_sys_modules.md)
- **Measured Environment:** `Python 3.14.7 free-threading build` (`sys._is_gil_enabled() == False`, `MSC v.1944 64-bit`) · `melder 0.2.8316` (`PYTHONPATH=src`)

> [!NOTE]
> Every finding below was empirically executed against the live `melder` `0.2.8316` source tree on free-threaded Python `3.14.7t` (`GIL disabled`) rather than inferred from static reading alone.

---

## Executive Summary of Assumptions Tested

| # | Assumption Tested | Verdict | Key Takeaway |
|---|---|---|---|
| **1** | Patching `sys.modules` (`Rift -> Frame -> Userland`) isolates concurrent `3.14t` threads & standard Python machinery | **Confirmed (with 2 rules)** | Works across 16 no-GIL threads (`0` errors, lock-free reads), `@dataclass`, `get_type_hints`, `deepcopy`, `inspect.getsource`, and `sqlite3`—**provided** unexecuted modules stay out of `sys.modules` and Tier 3 uses OverlayFS whiteout markers + shadow parent shells. |
| **2** | C extensions work transparently with a `dict`-subclassed `sys.modules` | **Nuanced (`_pickle` exception)** | DB/C extensions (`sqlite3`, `json`) and pure-Python `pickle._dumps` pass, **but C `_pickle` (`pickle.dumps`) raises `KeyError`** because `Modules/_pickle.c` reads `PyImport_GetModuleDict()` (`interp->imports.modules`) in C, bypassing `sys.modules`. |
| **3** | Defining a class inline in `execute_codegen` and calling `bind()` creates a `SyntheticModule` / saves source | **Refuted** | Inline `execute_codegen` classes get `__module__ == "builtins"`, and `SpellCrystal` records `root_module_kind = "unknown"` with **zero source retained**. `SyntheticModule` must be an explicit/automatic runtime home before `bind()`. |
| **4** | Agents in `permissive` codegen rooms can `import melder` to drive `Spellbook` / `Conduit` | **Refuted** | `permissive` admits `import subprocess` (`accepted: True`) while **refusing `import melder`** (`Import root 'melder' is not allowed`). Only `full_access` currently allows `import melder`. |
| **5** | Classes or `Protocol`s in different modules (`billing.Client` vs. `shipping.Client`) are isolated when bound | **Refuted** | `SpellInputUtils.normalize_frame_key` uses `cls.__name__.lower()` only—stripping `__module__` and `__qualname__`. Even two distinct `Protocol`s named `Repo` in separate modules collide when used as `spellframe=`. |
| **6** | Pure marshalled Python bytecode (`CodeType`, zero source text) works with `Spellbook.bind()` and `SpellCodeDigest` | **Confirmed (Runtime) / Gap (Custody)** | Bytecode-only modules produce the **exact same 64-char SHA-256 `spell_id`** as source modules and `meld()` cleanly, while `SpellCrystal` classifies them as `"unknown"` until a bytecode custody lane is added. |
| **7** | `rift.cleanup()` cleanly retires a Rift (as shown in docs/ops guides) | **Investigation Needed** | Direct `rift.cleanup()` leaves a cleaned entry in `Nexus._rifts_by_id` (and `remove_rift` intentionally refuses Rifts cleaned outside `Nexus`), causing subsequent `FrameACLBuilder.commit_change()` fan-outs to raise `RuntimeError`. See [`investigation_rift_cleanup_vs_nexus_remove_rift.md`](./investigation_rift_cleanup_vs_nexus_remove_rift.md). |

---

## Detailed Findings & Evidence

### Finding 1 — `ScopedSysModules` (`Rift -> Frame -> Userland`) Works Lock-Free on `3.14t`, Provided Two `importlib` Laws Hold

We stress-tested a 3-tier `ScopedModules(dict)` replacement for `sys.modules` with immutable copy-on-write per-scope dictionaries across **16 concurrent free-threaded workers** (`Barrier(16)` × `200` import assertions per thread = 3,200 concurrent imports with `GIL enabled: False`).

- **Measured result:** `0` thread errors; every Rift saw Frame `f1`'s shared `pkg.a` (`10`) alongside its own private override of `pkg.b` (`10 * (idx + 2)`); Frame `f1`'s live `pkg.b` remained unmutated (`15`); `'pkg' in sys.modules` in Userland remained `False`; `inspect.getsource()` and `copy.deepcopy()` succeeded.
- **Three non-obvious CPython `importlib` invariants uncovered during testing:**
  1. **Never insert an unexecuted module into `ScopedSysModules` before `Loader.create_module` / `materialize()`:**
     `importlib._bootstrap._find_and_load(name)` checks `sys.modules.get(name)` *first*. If an unexecuted module object is pre-inserted into `sys.modules`, `importlib` treats it as an already-loaded cache hit and **skips `exec_module` entirely** (leaving class/function attributes absent). Unexecuted modules must live in a scope-aware finder registry first and enter `ScopedSysModules` during `create_module` / `materialize`.
  2. **OverlayFS "Whiteout" Marker Required in Tier 3 (`Rift`):**
     When Frame Tier 2 already has `pkg.b` loaded in `sys.modules`, and Rift Tier 3 registers a new candidate `pkg.b` for lazy import, a naive Tier 3 miss falls through to Tier 2's old `pkg.b`—so `importlib` sees a cache hit and never calls `MetaPathFinder` for Tier 3's override! Placing a `_WHITEOUT` sentinel at `_rifts[(frame, rift)]["pkg.b"]` upon registration/unpublish forces `sys.modules.get("pkg.b")` to report a miss and load Tier 3's override cleanly.
  3. **Shadow Parent Package Shells Prevent Rift-to-Frame Attribute Leaks:**
     [`SyntheticModule._attach_to_parent_package`](../src/melder/crystallizer/synthetic_module.py) runs `setattr(parent_module, child_name, self)`. Wrapping Tier 2's `pkg` in a lightweight Tier 3 shadow `ModuleType` (delegating `__getattr__` to Tier 2's `pkg` for untouched submodules) prevented `r1`'s `pkg.b` override from mutating `f1`'s `pkg.b` attribute.

---

### Finding 2 — The C-API `PyImport_GetModuleDict()` Boundary (`_pickle` Trap)

Testing standard C extensions inside an active Frame scope (`('f1', None)`) revealed an exact C-API boundary:

- **`sqlite3` (C extension), `copy.deepcopy`, `inspect.getsource`, `@dataclass`, `typing.get_type_hints()`, and pure-Python `pickle._dumps` / `pickle._loads`:** **All succeeded (`True`).**
- **Standard `pickle.dumps(item_inst)` (backed by C `Modules/_pickle.c`):** **Raised `KeyError: 'pkg.a'`.**
  - **Root cause:** CPython's C `_pickle` implementation calls C-API `PyImport_GetModuleDict()`, which reads `PyInterpreterState.imports.modules` (the original C `dict` allocated at interpreter startup) via raw C `PyDict_GetItemWithError`—never consulting `sys.modules` or Python `dict` subclass methods.
  - **Design implication:** Because Melder checkpoints structure/source via `Crystallizer` rather than `pickle`, most workflows never hit `_pickle`. However, if user/library code pickles instances of synthetic classes (e.g., `multiprocessing` or Redis/Celery serializers), Melder will either need a `copyreg` dispatch hook for synthetic classes or an opt-in physical module alias (`_melder_rt.<scope>.pkg.a`) registered in `_orig_sys_modules`.

---

### Finding 3 — Inline `execute_codegen` Classes Default to `builtins` and Lose Source Custody

Executing the following inside a `full_access` `CodegenRiftSpace` with `Crystallizer` active:

```python
class InlineWorker:
    def run(self) -> int:
        return 7
conduit = command.get_conduit_by_name('probe-root')
sid = conduit.bind(spell=InlineWorker, existence='unique', permissions='create')
```

Produced the exact `SpellCrystal.describe()` payload:
- `InlineWorker.__module__`: `"builtins"` (because [`CodegenNamespaceBuilder.build`](../src/melder/nexus/rift/codegen_system/namespace/codegen_namespace_builder.py) leaves `"__name__"` unset in `globals_dict`).
- `root_module_name`: `"builtins"`
- `root_module_kind`: `"unknown"` ([`BinaryUnknownCustodyStrategy`](../src/melder/crystallizer/crystal_analysis/custody/binary_unknown_custody_strategy.py))
- `synthetic_module_sources`: `{}` (empty)

**Why this matters:** `Spellbook.bind()` does **not** create a `SyntheticModule` automatically. Any class authored inline during `execute_codegen` without first being housed in a `SyntheticModule` cannot be diffed by `MutationResearch` or restored on cold boot by `Crystallizer`. Making `SyntheticModule` a first-class public runtime primitive (or backing Rift execution with a default Rift `SyntheticModule`) closes this hole directly.

---

### Finding 4 — `permissive` Codegen Preset Blocks `import melder`

Running `validate_codegen` under the `permissive` codegen ACL profile returned:
- `import subprocess` -> `accepted: True`
- `import melder as md` -> `accepted: False`, `validation_issues: ["Import root 'melder' is not allowed in this codegen mode."]`

**Why this matters:** [`stdlib_import_sets.py`](../src/melder/nexus/acl/configurations/profiles/codegen/stdlib_import_sets.py) omits `"melder"` from `HYBRID_IMPORT_MODULE_ROOTS` and `PERMISSIVE_IMPORT_MODULE_ROOTS` while [`PROTECTED_GENERATION_MODULE_ROOTS`](../src/melder/nexus/acl/configurations/profiles/codegen/stdlib_import_sets.py) rightly blocks *materializing* over `"melder.*"`. If agents in codegen rooms are expected to import `melder` (`Spellbook`, `Conduit`, `SyntheticModule`, `Crystallizer`) without requiring unconstrained `full_access`, `"melder"` needs its own capability toggle or import-root entry.

---

### Finding 5 — Four Distinct Class & `Protocol` Name Collision Paths Confirmed

Testing two separate modules (`billing_mod` and `shipping_mod`) against one `Spellbook` / `AethericFrame` confirmed four collision behaviors:

1. **Same class name across different modules (bare bind):**
   `book.bind(spell=billing_mod.Client, existence="unique")` followed by `book.bind(spell=shipping_mod.Client, existence="unique")` raises:
   `RuntimeError: Binding signature already active in this frame: frame_key='client', binding_name='__default__'`
2. **Same `Protocol` name across different modules (`resolvable=False`):**
   `billing_mod.Repo` + `shipping_mod.Repo` raises `RuntimeError` on `frame_key='repo', binding_name='__default__'`.
3. **Same `Protocol` short name used as `spellframe=` across different modules:**
   Even when the implementation classes have *different* names (`ImplA` and `ImplB`), binding `spellframe=billing_mod.Repo, binding_name="impl"` and `spellframe=shipping_mod.Repo, binding_name="impl"` **still collides** (`frame_key='repo', binding_name='impl'`) because [`SpellInputUtils.normalize_frame_key`](../src/melder/utilities/helpers/general_helpers.py) reduces any class/Protocol to `frame.__name__.lower()` without module qualification.
4. **Same class reused under a second `binding_name`:**
   `book.bind(spell=billing_mod.Client, existence="unique", binding_name="secondary")` raises `RuntimeError: Spell ID collision detected` because `spell_id` is pure bytecode/class identity (`SpellCodeDigest`).

**Why this matters for multi-agent scale:** As soon as multiple agents author subsystems (`auth.Service`, `billing.Service`, `orders.Repository`, `inventory.Repository`), unqualified short-name `frame_key` normalization forces global naming coordination across agents. Preserving module-qualified keys (or optional `namespace` / module-scoped `spellframe` normalization) removes cross-module collisions while keeping human short names working when unambiguous.

---

### Finding 6 — Pure Python Bytecode (`CodeType` / `marshal`) Is Already 100% Identity-Compatible With `Bind` and `Meld`

Compiling source (`FastCalc` with docstrings and comments) via `compile(..., "exec")` -> `marshal.dumps` (`814` bytes) -> `marshal.loads` into an empty `types.ModuleType` with **zero source string present**:
- Produced the **exact same SHA-256 `spell_id`** (`source_spell_id_equals_bytecode_spell_id == True`) via [`SpellCodeDigest`](../src/melder/aether/spellbook/bind/spell_code_digest.py).
- Bound, conjured, and melded cleanly (`FastCalc().compute(6, 7) == 43`).
- `Crystallizer.get_spell_crystal(sid_bc).describe()` recorded `root_module_kind: "unknown"` only because `SyntheticModule` and `CrystalAnalyzer` currently expect `source_text: str` + `ast.parse`. Adding an optional `(bytecode_bytes, cache_tag, precomputed_imports_exports)` payload to `SyntheticModule` / `SyntheticCustodyStrategy` is all that is required to support source-less bytecode runtime worlds.

---

### Finding 7 — `Rift.cleanup()` vs. `Nexus.remove_rift()` Ownership & ACL Fan-Out Investigation

Tracked in detail in [`investigation_rift_cleanup_vs_nexus_remove_rift.md`](./investigation_rift_cleanup_vs_nexus_remove_rift.md). In [`agents/MELDER_AGENT_OPERATIONS.md`](../agents/MELDER_AGENT_OPERATIONS.md) (§9) and [`docs/advanced/nexus.md`](../docs/advanced/nexus.md), teardown is shown as `rift.cleanup()`, whereas [`Nexus.remove_rift()`](../src/melder/nexus/nexus.py) (`lines 1404–1406`, `1423–1424`) explicitly treats a Rift cleaned outside `Nexus` as an invalid state to refuse. Empirically:
- Calling `rift.cleanup()` marks the `Rift` cleaned without removing its entry from `Nexus._rifts_by_id`.
- Any subsequent ACL change on *any* frame (`FrameACLBuilder.commit_change()`) calls [`Nexus._refresh_rift_projection_sets_for_frames`](../src/melder/nexus/nexus.py), iterates `self._rifts_by_id.values()`, calls `rift.list_assigned_frame_names()`, and raises `RuntimeError: Rift has already been cleaned.`
- Whether this is documentation drift (`nexus.remove_rift(rift.id)` intended as the sole public retirement path) or a refresh/cleanup coordination gap is open for investigation.
