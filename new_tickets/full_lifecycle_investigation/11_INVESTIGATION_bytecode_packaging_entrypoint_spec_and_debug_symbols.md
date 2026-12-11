# Investigation 11: Bytecode Packaging (`BytecodeBundleCodec`), `AbiCompatibilityGate`, `EntrypointSpec`, `BytecodeCustodyError`, & `DebugSymbolArtifact`

- **Parent Epic:** [`00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md`](./00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md)
- **Verification Step:** Step 9 (Test Bytecode-Only `SpellExaminer`/`ProtocolCrafter` & Compare `.mld` ZIP vs SQLite vs `.pyz` -> RAISE to Mark)
- **Target Package Home:** `src/melder/crystallizer/packaging/` + `src/melder/crystallizer/crystals/entrypoint_crystal.py` + `src/melder/__main__.py`
- **Status:** Proposed Bytecode & Boot Specification — Verify Against Codebase & RAISE to Mark

---

## 1. Object 5: `EntrypointSpec` / `EntrypointCrystal` *(Replacing Vague `RuntimeAppRunner`)*

### 1.1 Exact Problem Solved
Look at [`CrystallizerBootstrap.bootstrap()`](../../src/melder/crystallizer/crystal_loader_system/bootstrap_loader.py) (`lines 354–480`): it activates `Crystallizer`, reloads local/remote checkpoints and formations, verifies the chain, calls `crystallizer.load_checkpoint(newest)` (rebuilding passive `AethericFrame`s, `Spellbook`s, and `Conduit`s in RAM), returns a `dict` report, and **exits**.

When booting a source-less container (`python -m melder run payments.mld`) with no hand-written `main.py`, Melder needs to know *which* Spell and method starts the application—without inventing a heavy framework runner class.

### 1.2 Proposed `EntrypointSpec` Contract
- **Fields (plain immutable value / `EntrypointCrystal` inside `PersistenceProfile` & Formations):**
  - `entrypoint_name: str = "default"` (supports multiple named entrypoints per world, e.g., `"web"`, `"worker"`, `"cli"`)
  - `frame_name: str` (e.g., `"payments_prod"`)
  - `conduit_name: str` (e.g., `"root"`)
  - `target_key: str` (e.g., `"HttpServer"`)
  - `callable_name: Optional[str] = None` (e.g., `"serve_forever"`; if `None`, calls the melded object itself)
  - `cli_script_name: Optional[str] = None` (e.g., `"payments-api"`, consumed by `ProjectScaffolder` for `pyproject.toml` `[project.scripts]`)
- **Execution (`python -m melder run <target> [--entrypoint default]`):**
  1. Boots the Formation / Checkpoint / `.mld` bundle.
  2. Resolves `target = Aether().get_frame(spec.frame_name).get_conduit(spec.conduit_name).meld(spec.target_key)`.
  3. Invokes `getattr(target, spec.callable_name)()` (or `target()`) inside `try: ... finally: Aether().cleanup()`.

---

## 2. Object 6: `BytecodeBundleCodec` + `AbiCompatibilityGate`

### 2.1 Honest Tradeoff Comparison of the 3 Bytecode Artifact Formats Explored

During our conversation, three candidate binary formats came up. The investigating agent should evaluate all three on Windows `Python 3.14t` and present the tradeoffs clearly to Mark in Step 9:

| Format Option | How It Stores Data | Direct `python app.<ext>` Execution? | Live `PROMOTE_GROUP` Delta Hot-Patching? | Pros / Cons |
| :--- | :--- | :---: | :---: | :--- |
| **Option A: `.mld` Structured ZIP Container (Recommended Primary)** | Standard ZIP with root `__main__.pyc` + `META/abi_manifest.json` + `META/formation.json` + `BYTECODE/<module_id>.pyc` | **YES** (`zipimport` runs root `__main__.pyc` natively — **verified `RC: 0` on Windows `3.14.7t`!**) | **YES** (`bundle_kind="delta_promotion"` loads directly into `Crystallizer`) | Zero external dependencies; clean UTF-8 JSON manifests alongside raw un-inflated binary `.pyc` blobs; verified on Windows `3.14.7t` that `zipfile.ZipFile(sys.argv[0], "r")` reads `META/*` cleanly while CPython executes `__main__.pyc`! |
| **Option B: `.mld` SQLite Single-File Bundle** | SQLite DB file with `abi_manifest`, `formation_json`, and `module_bytecode (module_id TEXT PRIMARY KEY, code_bytes BLOB)` tables | Only via `python -m melder run app.mld` | **YES** (transactional SQLite reads; aligns with `sqlite_mesh_adapter.py`) | Matches Melder's existing `sqlite_mesh_adapter.py` idioms; atomic single-file reads/updates; cannot be invoked directly as `python app.mld` without `-m melder run`. |
| **Option C: Pure PEP 552 `.pyz` Python Zipapp** | Standard `zipapp` containing `<pkg>/*.pyc` (`_code_to_hash_pyc`) + `_melder_wiring.pyc` + `__main__.pyc` | **YES** (100% vanilla Python `zipimport`, doesn't even need `Crystallizer`!) | **NO** (static boot archive; no `Formation` or delta manifest inside) | Great lightweight export mode on `WorkspaceEmitter` for simple stateless CLI/microservice shipping, but lacks Crystallizer delta hot-patching. |

*(Note: Option A gives both `python app.mld` AND full Crystallizer Formation + Delta hot-patching in one format, or Option C can be an export flag alongside Option A/B!)*

### 2.2 `AbiCompatibilityGate` — Mandatory Pre-`marshal.loads()` Safety & Digest Gate

Why is `AbiCompatibilityGate` mandatory *before* calling `marshal.loads()`?
1. **Memory Safety:** Python's `marshal.loads()` is not safe on corrupted, truncated, or wrong-interpreter bytes and can **segfault CPython in C**.
2. **`SpellCodeDigest` `-O` Optimization Parity (`src_architecture.md:196-205` & `spell_code_digest.py:62`):** Running Python with `-O` (`sys.flags.optimize == 1`) strips `assert` statements and `__debug__` branches, changing compiled opcodes and moving `spell_id`s on `assert`-bearing targets!

**Strict Pre-`marshal` Verification Order:**
1. Check `bundle_format_version` major compatibility (`RecordVersion`).
2. Check `magic_number_hex == importlib.util.MAGIC_NUMBER.hex()`.
3. Check `cache_tag == sys.implementation.cache_tag` (`cpython-314`) and `gil_enabled == sys._is_gil_enabled()` (`False`).
4. Check **`optimize_level == sys.flags.optimize`** (`0`, `1`, or `2`).
5. Verify installed wheel versions in `importlib.metadata` satisfy `distribution_provenance`.
6. Run optional `signature_verifier(manifest_bytes, signature_dict)` callback if configured by the host.
7. Verify `hashlib.sha256(pyc_bytes).hexdigest() == expected_sha256` for every `BYTECODE/<module_id>.pyc` blob **before** `marshal.loads()` executes a single byte!

---

## 3. Runtime Fencing on Source-Less Bytecode Hosts (`BytecodeCustodyError` / `text_unavailable`)

On a host booted from bytecode (`ModuleCrystal.custody_mode == "bytecode"`, `SyntheticModule.source_text is None`):
- **Works 100% identically to source hosts:** `Spellbook.bind` / `bind_inactive`, `SpellCodeDigest`, `SpellExaminer` (verify all profile inspectors in Step 9!), `Conduit.meld`, `Conduit.notch_spells` (`PROMOTE_GROUP` forward & `<1ms` rollback!), `FrameViewer`, `Workstation`, `RiftMemorySystem`, `research_residency`, `research_impact`, `research_history`, and `Crystallizer` checkpointing.
- **Cleanly fenced (never crashes with `TypeError` or `OSError`):**
  - `PartDiffStrategy` (`part_diff_strategy.py:24-27`) already returns honest `text_unavailable` diagnostics—verify all other `MutationResearch` AST verbs (`StructuralSynthesizer`, `preview_candidate`), `ProtocolCrafter` source-file updaters, and `WorkspaceEmitter.emit_source` raise/report `BytecodeCustodyError` (`text_unavailable`) cleanly.

---

## 4. Object 7: `DebugSymbolArtifact` (`*.mld.symbols.json`)

1. During `BytecodeBundleCodec` compilation on the build host, `compile(source_text, filename=f"melder://{module_name}@{module_crystal_id}", mode="exec")` bakes the virtual URI and exact `co_lines()` bytecode-to-line table into `CodeType` while shipping **zero** source lines in `.mld`.
2. In CI/build storage (never deployed to customer/prod hosts), `BytecodeBundleCodec` emits `payments.mld.symbols.json` (and `patch_01.mld.symbols.json` for deltas) mapping `module_crystal_id -> {module_name, original_path, source_sha256, actor, reason, metadata, lines: {lineno: text}}`.
3. `DebugSymbolArtifact.hydrate_traceback(raw_traceback, symbol_paths)` rewrites `File "melder://payments.checkout@01J9PATCH1", line 142` into full source-annotated stack traces with exact hot-patch authorship!

---

## 5. Newly Verified `Python 3.14.7t` Bytecode Findings & Step 9 Escalation Checklist (RAISE to Mark)

### Empirically Verified Already (Re-Verify & Confirm in Step 9):
1. **`SpellExaminer` (`"general"` and `"detailed"` profiles) & `ProtocolCrafter().craft_protocol_code(cls)` BOTH PASS (`True`) on Pure Bytecode Classes (`source_text = None`):**
   - Verified on `Python 3.14.7t`: compiling `class PaySvc` (with `Optional[str]` annotations, defaults, and `assert`) via `compile` -> `marshal.dumps` -> `marshal.loads` into an empty `ModuleType` with **no** `linecache` or `.py` file succeeded on `Spellbook.bind`, `SpellExaminer().create_profile(cls, "general")`, `SpellExaminer().create_profile(cls, "detailed")`, AND `ProtocolCrafter().craft_protocol_code(cls)` (`@runtime_checkable class IPaySvc(Protocol): ...`)!
2. **Optimization Levels `0` vs `1` (`-O`) vs `2` (`-OO`) ALL Move `SpellCodeDigest`:**
   - Verified on `Python 3.14.7t`: `spell_id(optimize=0) != spell_id(optimize=1)` (`assert` stripped) **AND** `spell_id(optimize=1) != spell_id(optimize=2)`! Therefore, `AbiCompatibilityGate` **must** strictly enforce `optimize_level == sys.flags.optimize` across all three levels (`0`, `1`, `2`).
3. **Windows `.mld` ZIP Execution (`python app.mld` Reading Its Own `META/*`):**
   - Verified on Windows `Python 3.14.7t`: a `.mld` ZIP containing `__main__.pyc` + `META/abi.json` executed via `python app.mld` (`RC: 0`) and opened `zipfile.ZipFile(sys.argv[0], "r")` from inside `__main__.pyc` with zero Windows file-lock conflict!

### Remaining Step 9 Checks to Run & RAISE to Mark:
1. Check every nested inspector under `src/melder/aether/spellbook/spell_compiler/spell_examiner/inspectors/` for edge-case targets (closures, `@property`, `@classmethod`, generics) on bytecode-only modules to ensure zero hidden `inspect.getsource` calls remain.
2. **STOP & RAISE Step 9 to Mark:** Present the verified bytecode probe results and ask Mark to choose between **Option A (`.mld` ZIP)**, **Option B (`.mld` SQLite)**, and **Option C (`.pyz`)** (plus optional signing callback).
