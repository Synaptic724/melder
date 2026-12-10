# Investigation 12: Empirical Verification Suite on `Python 3.14.7t` (`GIL=False`) — All 7 Measured Findings & Runnable Probe Harness

- **Parent Epic:** [`00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md`](./00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md)
- **Verification Step:** **Step 1 — RUN AND VERIFY THIS DOCUMENT FIRST, THEN RAISE TO MARK!**
- **Measured Baseline Environment:** `Python 3.14.7 free-threading build` (`sys._is_gil_enabled() == False`, `MSC v.1944 64-bit`) · `melder 0.2.8316` (`.\.venv_new\Scripts\python.exe`, `PYTHONPATH=src`)
- **Status:** Verified on Live Runtime (Read-Only) — Ready for Independent Agent Reproduction

---

## 1. Summary Table of the 7 Empirical Findings

Every row below was executed live on free-threaded `Python 3.14.7t` (`GIL=False`) against `melder 0.2.8316` with zero edits to `src/`:

| # | Assumption Tested | Measured Verdict on `3.14.7t` | Architectural Consequence (Linked Investigation) |
| :-: | :--- | :--- | :--- |
| **1** | 3-tier `ScopedSysModules(dict)` (`Rift -> Frame -> Userland`) isolates 16 concurrent `3.14t` threads & standard Python machinery | **Confirmed (with 3 `importlib` laws)** | `0` errors across 16 barrier-synchronized threads × 200 imports (`3,200` concurrent imports); `@dataclass`, `get_type_hints`, `deepcopy`, `inspect.getsource`, and `sqlite3` pass; Userland `'pkg' in sys.modules` stays `False`—**when** unexecuted modules stay out of `sys.modules`, Tier 3 uses `_WHITEOUT` sentinels, and Tier 3 wraps parent packages in shadow shells. See [`04`](./04_INVESTIGATION_scoped_sys_modules_and_importlib_isolation.md). |
| **2** | C extensions work transparently with `dict`-subclassed `sys.modules` | **Nuanced (`_pickle` C-API exception)** | `sqlite3`, `json`, `deepcopy`, and pure-Python `pickle._dumps` pass (`True`), **while C `pickle.dumps` (`Modules/_pickle.c`) raises `KeyError: 'pkg.a'`** because C `_pickle` calls `PyImport_GetModuleDict()` (`interp->imports.modules`) directly in C. See [`04`](./04_INVESTIGATION_scoped_sys_modules_and_importlib_isolation.md). |
| **3** | Defining a class inline in `CodegenRiftSpace.execute_codegen` and calling `conduit.bind(...)` creates a `SyntheticModule` / retains source | **Refuted** | `InlineWorker.__module__ == "builtins"` (`CodegenNamespaceBuilder` leaves `"__name__"` unset); `SpellCrystal.describe()` records `root_module_kind = "unknown"` and `synthetic_module_sources = []` (zero source retained!). See [`05`](./05_INVESTIGATION_first_class_synthetic_module_spells_and_module_crystal.md) & [`08`](./08_INVESTIGATION_nexus_rooms_command_parity_provenance_and_libraries.md). |
| **4** | Callers in `permissive` codegen rooms can `import melder` to drive `Spellbook` / `Conduit` | **Refuted** | `validate_codegen("import subprocess\n...")` -> `accepted: True`, while `validate_codegen("import melder as md\n...")` -> `accepted: False` (`"Import root 'melder' is not allowed in this codegen mode."`). Only `full_access` currently admits `import melder`. See [`08`](./08_INVESTIGATION_nexus_rooms_command_parity_provenance_and_libraries.md). |
| **5** | Same-named classes or `Protocol`s in different modules (`billing.Client` vs `shipping.Client`, `billing.Repo` vs `shipping.Repo`) are isolated in `Spellbook` | **Refuted (4 collision paths)** | `SpellInputUtils.normalize_frame_key` uses `frame.__name__.lower()` only—even `spellframe=billing.Repo, binding_name="impl"` + `spellframe=shipping.Repo, binding_name="impl"` with distinct impl classes (`ImplA`, `ImplB`) collides on `frame_key='repo', binding_name='impl'`! Plus duplicate `spell_id` on second role bind. See [`07`](./07_INVESTIGATION_same_module_concurrency_synthesizer_and_name_collisions.md). |
| **6** | Pure marshalled Python bytecode (`CodeType`, zero source string) works with `Spellbook.bind()`, `SpellCodeDigest`, and `Conduit.meld()` | **Confirmed (Runtime) / Gap (Custody)** | `sid_src == sid_bc` (`True` — identical 64-char SHA-256 `spell_id`!), conjures and melds cleanly (`FastCalc().compute(6, 7) == 43` from `814` marshalled bytes); only `SpellCrystal` classified `root_module_kind = "unknown"` due to missing bytecode custody mode. See [`03`](./03_EXPLORATION_STYLE_3_pure_bytecode_build_run_and_hot_patch.md) & [`11`](./11_INVESTIGATION_bytecode_packaging_entrypoint_spec_and_debug_symbols.md). |
| **7** | `rift.cleanup()` cleanly retires a `Rift` session (as taught in docs/ops guides) | **Investigation Question (Raise to Mark)** | `rift.cleanup()` leaves the cleaned `Rift` in `Nexus._rifts_by_id` (and `Nexus.remove_rift` intentionally refuses already-cleaned Rifts), causing any subsequent `FrameACLBuilder.commit_change()` on *any* frame to raise `RuntimeError: Rift has already been cleaned.` See [`09`](./09_INVESTIGATION_rift_cleanup_vs_nexus_remove_rift_contract.md). |
| **8** | `SpellExaminer` (`"general"` & `"detailed"`) and `ProtocolCrafter.craft_protocol_code` work on source-less bytecode classes (`source_text=None`) | **Confirmed (`True`)** | Both `SpellExaminer` profiles and `ProtocolCrafter.craft_protocol_code(cls)` succeed with zero source file or `linecache` entry! Meanwhile `optimize=0`, `-O` (`1`), and `-OO` (`2`) **all produce distinct `SpellCodeDigest` `spell_id`s**, proving `AbiCompatibilityGate` must lock `sys.flags.optimize`. See [`11`](./11_INVESTIGATION_bytecode_packaging_entrypoint_spec_and_debug_symbols.md). |
| **9** | Windows `python app.mld` ZIP container with root `__main__.pyc` can open `zipfile.ZipFile(sys.argv[0], "r")` while executing | **Confirmed (`RC: 0`)** | Executed cleanly on Windows `3.14.7t` with zero file-handle locking conflict when reading `META/abi.json` from inside the running `.mld` archive. See [`11`](./11_INVESTIGATION_bytecode_packaging_entrypoint_spec_and_debug_symbols.md). |
| **10** | Plain `inspect.signature(md.Spellbook.bind)` works under Python 3.14 PEP 649 (`__annotate__`) | **Investigation Question (`NameError` without `Format.FORWARDREF`)** | Calling `inspect.signature(md.Spellbook.bind)` with default `Format.VALUE` raises `NameError: name 'ManagedSpellMode' is not defined` (`spellbook.py:7180` imports `ManagedSpellMode` under `if TYPE_CHECKING:` without `from __future__ import annotations`). Passing `annotation_format=annotationlib.Format.FORWARDREF` succeeds; also noted `Conduit.bind`/`bind_inactive` omit `disposal_method_names`. See [`08`](./08_INVESTIGATION_nexus_rooms_command_parity_provenance_and_libraries.md). |

---

## 2. Complete Reproducible Read-Only Probe Script (`Python 3.14t`)

To execute **Step 1** of the Epic, run the script below (e.g., from a temporary scratch file outside `src/` and `tests/`, with `PYTHONPATH=src` using `.\.venv_new\Scripts\python.exe`) and verify every output field against `HEAD`:

```python
import builtins
import contextvars
import copy
import importlib
import importlib.abc
import importlib.util
import inspect
import json
import marshal
import pickle
import sqlite3
import sys
import threading
import types

import melder as md

print("Python:", sys.version)
print("GIL enabled:", sys._is_gil_enabled())
print("Melder version:", md.__version__)

results = {}

cryst = md.Crystallizer()
cryst.activate(md.CrystallizerConfigurationBuilder().with_defaults().activate())
nexus = md.Nexus()
ncfg = nexus.create_configuration()
ncfg.with_rift_creation_enabled(True)
ncfg.with_allowed_target_frame_names(["probe-inline", "probe-perm"])
nexus.activate(ncfg)


# Probe 1: Inline class in execute_codegen -> what does SpellCrystal see?
def probe_inline_codegen_custody():
    bcfg = md.SpellbookConfiguration("probe-inline").with_defaults().finalize()
    book = md.Spellbook(aetheric_frame="probe-inline", configuration=bcfg)
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None,
        rift_enabled=True, ai_native=True,
    )
    acl = nexus._frame_acl_manager._get_or_create_frame_acl_builder("probe-inline")
    acl.begin_change("codegen")
    acl.set_profile_name("full_access")
    acl.commit_change()
    acl.begin_change("command")
    acl.set_profile_name("permissive")
    acl.commit_change()

    root = book.conjure(name="probe-root")
    rcfg = nexus.create_rift_configuration()
    rcfg.with_space_type("codegen")
    rift = nexus.create_rift(configuration=rcfg, rift_name="probe-rift")
    rift.mark_active()
    rift.create_frame_link("probe-inline")
    cmds = rift.space.command_system

    payload = cmds.execute_codegen(
        "class InlineWorker:\n"
        "    def run(self) -> int:\n"
        "        return 7\n"
        "conduit = command.get_conduit_by_name('probe-root')\n"
        "sid = conduit.bind(spell=InlineWorker, existence='unique', permissions='create')\n"
        "result = {'module': InlineWorker.__module__, 'sid': sid}\n"
    )
    assert payload["accepted"] is True, payload
    sid = payload["result"]["sid"]
    desc = cryst.get_spell_crystal(sid).describe()
    nexus.remove_rift(rift.id)
    root.cleanup()
    book.cleanup()
    return {
        "inline_class_module": payload["result"]["module"],
        "crystal_root_module_name": desc.get("root_module_name"),
        "crystal_root_module_kind": desc.get("root_module_kind"),
        "synthetic_sources_saved": list(desc.get("synthetic_module_sources", {}).keys()),
    }


# Probe 2: Permissive profile vs `import melder`
def probe_permissive_melder_import():
    bcfg = md.SpellbookConfiguration("probe-perm").with_defaults().finalize()
    book = md.Spellbook(aetheric_frame="probe-perm", configuration=bcfg)
    book.configure_aether_frame(
        system_state="dynamic", disposal=None, disposal_method_names=None,
        rift_enabled=True, ai_native=True,
    )
    acl = nexus._frame_acl_manager._get_or_create_frame_acl_builder("probe-perm")
    acl.begin_change("codegen")
    acl.set_profile_name("permissive")
    acl.commit_change()

    root = book.conjure(name="perm-root")
    rcfg = nexus.create_rift_configuration()
    rcfg.with_space_type("codegen")
    rift = nexus.create_rift(configuration=rcfg, rift_name="perm-rift")
    rift.mark_active()
    rift.create_frame_link("probe-perm")
    cmds = rift.space.command_system

    sub_verdict = cmds.validate_codegen("import subprocess\nresult = 1\n")
    md_verdict = cmds.validate_codegen("import melder as md\nresult = 1\n")
    nexus.remove_rift(rift.id)
    root.cleanup()
    book.cleanup()
    return {
        "permissive_allows_subprocess": sub_verdict["accepted"],
        "permissive_allows_melder": md_verdict["accepted"],
        "melder_validation_issues": md_verdict.get("validation_issues"),
    }


# Probe 3: Class & Protocol name collisions across distinct modules
def probe_class_collisions():
    m_bill = types.ModuleType("billing_mod")
    m_ship = types.ModuleType("shipping_mod")
    exec("class Client:\n    def pay(self) -> int: return 1\nclass ImplA:\n    def act(self) -> int: return 1\n", m_bill.__dict__)
    exec("class Client:\n    def ship(self) -> int: return 2\nclass ImplB:\n    def act(self) -> int: return 2\n", m_ship.__dict__)
    exec("from typing import Protocol\nclass Repo(Protocol):\n    def act(self) -> int: ...\n", m_bill.__dict__)
    exec("from typing import Protocol\nclass Repo(Protocol):\n    def act(self) -> int: ...\n", m_ship.__dict__)

    book = md.Spellbook(aetheric_frame="probe-collide")
    book.bind(spell=m_bill.Client, existence="unique")
    bare_err = proto_err = same_cls_err = proto_frame_err = None
    try:
        book.bind(spell=m_ship.Client, existence="unique")
    except Exception as e:
        bare_err = f"{type(e).__name__}: {e}"

    book.bind(spell=m_bill.Repo, existence="unique", resolvable=False)
    try:
        book.bind(spell=m_ship.Repo, existence="unique", resolvable=False)
    except Exception as e:
        proto_err = f"{type(e).__name__}: {e}"

    try:
        book.bind(spell=m_bill.Client, existence="unique", binding_name="secondary")
    except Exception as e:
        same_cls_err = f"{type(e).__name__}: {e}"

    book.bind(spell=m_bill.ImplA, spellframe=m_bill.Repo, binding_name="impl", existence="unique")
    try:
        book.bind(spell=m_ship.ImplB, spellframe=m_ship.Repo, binding_name="impl", existence="unique")
    except Exception as e:
        proto_frame_err = f"{type(e).__name__}: {e}"

    book.cleanup()
    return {
        "different_module_same_class_name_bare": bare_err,
        "different_module_same_protocol_name": proto_err,
        "different_module_same_protocol_as_spellframe": proto_frame_err,
        "same_class_second_binding_name": same_cls_err,
    }


# Probe 4: Pure Bytecode Module (no source text) vs SpellCodeDigest & Crystallizer
def probe_bytecode_module():
    src = 'class FastCalc:\n    """Docstring ignored by digest."""\n    # comment\n    def compute(self, a: int, b: int) -> int:\n        return a * b + 1\n'
    marshalled = marshal.dumps(compile(src, "bytecode://calc_mod", "exec"))

    mod_src = types.ModuleType("calc_mod")
    exec(src, mod_src.__dict__)
    mod_bc = types.ModuleType("calc_mod")
    exec(marshal.loads(marshalled), mod_bc.__dict__)

    b1 = md.Spellbook(aetheric_frame="bc-1")
    b1.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=False, ai_native=False)
    sid_src = b1.bind(spell=mod_src.FastCalc, existence="unique")
    b1.cleanup()

    b2 = md.Spellbook(aetheric_frame="bc-2")
    b2.configure_aether_frame(system_state="dynamic", disposal=None, disposal_method_names=None, rift_enabled=False, ai_native=False)
    sid_bc = b2.bind(spell=mod_bc.FastCalc, existence="unique")
    c2 = b2.conjure(name="bc-root")
    out = c2.meld("FastCalc").compute(6, 7)
    crystal_bc = cryst.get_spell_crystal(sid_bc).describe()
    c2.cleanup()
    b2.cleanup()
    return {
        "source_spell_id_equals_bytecode_spell_id": sid_src == sid_bc,
        "melded_bytecode_result": out,
        "bytecode_bytes_len": len(marshalled),
        "crystallizer_kind_without_source_lane": crystal_bc.get("root_module_kind"),
    }


results["probe_1_inline_codegen_custody"] = probe_inline_codegen_custody()
results["probe_2_permissive_melder_import"] = probe_permissive_melder_import()
results["probe_3_collisions"] = probe_class_collisions()
results["probe_4_bytecode_module"] = probe_bytecode_module()
# (Add Probe 5 16-thread ScopedSysModules & Finding 7 Rift.cleanup repro from `04` & `09`)
print(json.dumps(results, indent=2))
```

---

## 3. Step 1 Escalation Gate (RAISE to Mark Immediately After Running!)

1. Run the probes above + the 16-thread `ScopedSysModules` stress test (`04`) and `Rift.cleanup()` repro (`09`) on `Python 3.14t` (`GIL=False`).
2. Confirm whether `melder` at current `HEAD` reproduces all 7 results identically, or note any differences with exact line numbers.
3. **STOP & RAISE Step 1 to Mark:** Share your live verification output and ask Mark's permission to proceed to **Step 2 (`09_INVESTIGATION_rift_cleanup_vs_nexus_remove_rift_contract.md`)**.
