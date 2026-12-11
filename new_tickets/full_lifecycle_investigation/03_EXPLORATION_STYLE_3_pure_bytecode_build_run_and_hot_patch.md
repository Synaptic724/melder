# Exploratory Style 3: Pure Bytecode Build, Packaging, Source-Less Cold Boot, Zero-Downtime Bytecode Hot-Patching & Multi-Pod Scaling

- **Parent Epic:** [`00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md`](./00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md)
- **Verification Step:** Step 12 (Final End-to-End Synthesis & Implementation Tranche Plan)
- **Status:** Proposed Investigation Walkthrough — Verify Against Codebase & RAISE to Mark

---

## 1. What Style 3 Is & Why Melder's Kernel Already Has Its Hardest Prerequisite

In **Exploratory Style 3**, an application built and verified in Style 1 or Style 2 is **compiled, packaged, shipped, cold-booted, operated, and live-hot-patched at runtime using ONLY compiled Python bytecode (`types.CodeType` / `.pyc`), with ZERO `.py` source files or source strings on the target host.**

### Why Style 3 Fits Melder Naturally (Empirically Verified on `Python 3.14.7t`)
Look at [`SpellCodeDigest`](../../src/melder/aether/spellbook/bind/spell_code_digest.py) (`lines 44–62`, `507–572`, `TAG = "v5-code"`):
- `SpellCodeDigest` **already computes `spell_id` purely from compiled `CodeType` instructions (`co_code` opcodes, `co_consts`, `co_names`, `co_varnames`, `co_exceptiontable`, Python 3.14 PEP 649 `__annotate_func__`, and `sys.implementation.cache_tag`)**—ignoring comments, docstrings (`inspect.CO_HAS_DOCSTRING`), and line numbers!
- In Probe 4 ([`12_EMPIRICAL_PROBE_SUITE`](./12_EMPIRICAL_PROBE_SUITE_python_314t_findings_and_repro_harness.md)), compiling `FastCalc` to `marshal.dumps(code_obj)` (`814` bytes), throwing away the source string, and executing `marshal.loads` into an empty `ModuleType` produced the **exact same 64-char SHA-256 `spell_id`**, conjured, and melded cleanly (`FastCalc().compute(6, 7) == 43`)!

---

## 2. Every Missing Piece Required to Make Style 3 Production-Grade

1. **Bytecode Execution Mode on `SyntheticModule` (`05`):**
   - Today `SyntheticModule` (`synthetic_module.py:415-420`, `946`) requires non-empty `source_text: str` and runs `exec(self._source_text, ...)`. Adding `SyntheticModule.from_bytecode(module_name, code_object, code_sha256, ...)` (`source_text=None`, `custody_mode="bytecode"`) lets `RestoreEngine` unfold bytecode `ModuleCrystal`s directly into Tier 2 `ScopedSysModules`.
2. **Binary Bundle Format & Pre-`marshal` `AbiCompatibilityGate` (`11`):**
   - Today `CrystallizerCache` (`crystallizer_cache.py:172-175`) writes UTF-8 `.json` files inside `<melder_pkg>/__melder_cache__/`.
   - Raw `marshal.loads()` **segfaults CPython** on corrupted or wrong-magic bytes, and running under `python -O` (`sys.flags.optimize == 1`) strips `assert` statements and **changes `SpellCodeDigest` `spell_id`s** (`src_architecture.md:196-205` & `spell_code_digest.py:62`)!
   - `BytecodeBundleCodec` + `AbiCompatibilityGate` ([`11`](./11_INVESTIGATION_bytecode_packaging_entrypoint_spec_and_debug_symbols.md)) validates `MAGIC_NUMBER`, `cache_tag` (`cpython-314`), `gil_enabled` (`False`), `optimize_level` (`sys.flags.optimize`), `distribution_provenance`, optional cryptographic signature, and per-blob SHA-256 **before** calling `marshal.loads()`.
3. **Boot `EntrypointSpec` (`11`):**
   - `CrystallizerBootstrap.bootstrap()` (`bootstrap_loader.py:469-480`) rebuilds passive `Conduit`s and returns a `dict`. `EntrypointSpec(frame_name="payments_prod", conduit_name="root", target_key="HttpServer", callable_name="serve_forever")` lets `python payments.mld` or `python -m melder run payments.mld` actually start the server and clean `Aether()` in `finally:`.
4. **Honest Bytecode-Host Fencing (`BytecodeCustodyError` / `text_unavailable`):**
   - Runtime inspection (`FrameViewer`, `SpellExaminer`, `CapabilityCommandSystem`, `Workstation`, `RiftMemorySystem`, `research_residency`, `research_impact`, `research_history`) works identically on bytecode hosts, while AST source tools (`PartDiffStrategy` — which *already* has `text_unavailable` semantics at `part_diff_strategy.py:24-27`! — `StructuralSynthesizer`, and `.py` `WorkspaceEmitter`) cleanly report bytecode-only custody instead of crashing.
5. **Detached `DebugSymbolArtifact` (`11`):**
   - Compiling with `filename=f"melder://{module_name}@{module_crystal_id}"` embeds virtual filenames and `co_lines()` line numbers in `CodeType` without shipping source text; `payments.mld.symbols.json` kept in CI maps `(module_crystal_id, lineno)` back to exact source lines + notch provenance (`actor`, `reason`).

---

## 3. End-to-End Walkthrough: Build -> Cold Boot -> Live Delta Hot-Patch -> Instant Rollback -> Multi-Pod Scaling

### Stage 1 — Build / CI Seal (`payments.mld` + `payments.mld.symbols.json`)
1. After all tests pass in Style 1 or Style 2 on the build host, `BytecodeBundleCodec.pack_formation(...)` compiles every active `ModuleCrystal` into deterministic bytecode (`optimize_level = sys.flags.optimize`), writes `payments.mld` (containing `META/abi_manifest.json`, `META/formation.json` with `source_text=None`, `BYTECODE/<module_id>.pyc`, and root `__main__.pyc`), and saves `payments.mld.symbols.json` to private CI storage.

### Stage 2 — Source-Less Cold Boot on Production Pod
1. Production image contains only `python3.14t` + `melder` + third-party wheels (`httpx`, `pydantic`) + `payments.mld` (**zero `.py` source anywhere**).
2. `python payments.mld` (or `python -m melder run payments.mld`):
   - Passes `AbiCompatibilityGate` + SHA-256 verification.
   - Hydrates bytecode `ModuleCrystal`s in topological `module_load_order` (parallelizable per level!) into Frame `"payments_prod"` Tier 2 `ScopedSysModules`.
   - `RestoreEngine` replays `Spellbook`s, `Spell`s (`SpellCodeDigest` verifies `spell_id == expected_spell_id` 1:1!), `Conduit`s, contracts, and clusters.
   - Invokes `EntrypointSpec` -> `conduit.meld("HttpServer").serve_forever()`.

### Stage 3 — Zero-Downtime Bytecode Hot-Patch (`patch_01.mld`) & `<1ms` Instant Rollback
1. **Hot-Patch Forward:**
   - Upstream build node fixes a rounding bug in `payments.tax_math` (`v2`) + `CheckoutService` (`v2`) and emits a 10 KB `patch_01.mld` (`bundle_kind="delta_promotion"`, carrying `expected_from_spell_id` preconditions + new bytecode blobs + `actor`/`reason`/`metadata`).
   - Live prod pod runs `crystallizer.apply_bytecode_delta("patch_01.mld")`:
     - Verifies `AbiCompatibilityGate` + SHA-256 *before* `marshal.loads`.
     - Hydrates `tax_math@v2` and `checkout@v2` as copy-on-write bytecode `SyntheticModule`s (`v1` stays intact in memory!).
     - Stages via `bind_inactive` and commits `conduit.notch_spells([tax_math_v2, checkout_mod_v2, checkout_svc_v2], ...)` via `PROMOTE_GROUP` (`TransactionMediator`).
     - Under **"Structure Is the Contract"**, in-flight HTTP calls on `v1` finish undisturbed; `ConduitLineageGateOps` drains/swaps in `<1ms`; new `meld()` calls resolve `v2`!
2. **Instant Sub-Millisecond Rollback (Zero Disk/Network Needed!):**
   - If error metrics spike 30 seconds after `patch_01.mld`, `tax_math@v1` and `CheckoutService@v1` are **still parked right inside their `SpellIndex`es in RAM**!
   - Calling `conduit.notch_spells([tax_math_v1, checkout_mod_v1, checkout_svc_v1], reason="Rollback patch_01 latency regression")` switches traffic back to `v1` in `<1ms`!

### Stage 4 — Horizontal Scaling Reality (1 `3.14t` Process vs. `N` Pods Behind a Load Balancer)
- **Vertical Scaling (1 Host, Many Cores):** Melder scales vertically inside a single `Python 3.14t` no-GIL process via lock-free `ScopedSysModules` reads, `Conduit` pools, `ManagedSpellMode`, and fast-door `meld()`.
- **Horizontal Scaling (`N` OS Processes / `N` Kubernetes Pods):** `Aether` is strictly **process-local shared memory**—notching Pod 1 in RAM does **not** magically mutate Pods 2..N!
  - Therefore, horizontal multi-pod deployments operate in one of two explicit, honest patterns (outside any magic distributed-memory illusion):
    1. **Immutable Pod Rollout (Standard Cloud-Native):** Build node seals `payments_v2.mld` (or stores Formation `v2` in `ExternalPersistenceManager`); orchestrator rolls replacement pods booting `payments_v2.mld`.
    2. **Coordinated External Mesh Reload (Zero-Restart Fleet Hot-Patch):** Build node pushes delta/formation `v2` into `ExternalPersistenceManager` (Postgres/S3); an external control-plane / sidecar notifies Pods 1..N to pull the verified bytecode delta and execute local `PROMOTE_GROUP` (`notch_spells`). Melder provides the deterministic single-pod `ExternalPersistenceManager` pull + `apply_bytecode_delta` + `PROMOTE_GROUP` primitives; fleet rollout coordination stays outside Melder (Guardrail 1).

---

## 4. Step 12 Agent Verification & Final Escalation Checklist (RAISE to Mark)

1. Verify every link of Stages 1–4 against your Step 1–9 subsystem findings.
2. Confirm that instant rollback (`v2 -> v1` via `PROMOTE_GROUP`) works cleanly for both `SpellIndex` class pointers AND Tier 2 `ScopedSysModules` active `SyntheticModule` pointers when `v1` and `v2` are both bytecode-backed modules!
3. **STOP & RAISE Step 12 to Mark:** Present your verified Style 3 findings alongside a proposed, dependency-ordered **Implementation Epic & Story Breakdown** incorporating Mark's rulings from Steps 1–11.
