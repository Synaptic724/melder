# Investigation 05: Two-Grain Versioning (`Modules` + `Spells`), First-Class `SyntheticModule` in `Spellbook`, Conduit Module Injection, and `ModuleCrystal`

- **Parent Epic:** [`00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md`](./00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md)
- **Verification Step:** Step 4 (Audit `Bind`, `SpellCodeDigest`, `PersistenceProfile`'s 11 Crystals, & `RestoreEngine` -> RAISE to Mark)
- **Target Package Homes:** `src/melder/aether/spellbook/` (`SyntheticModule` + `Bind` + `SpellCodeDigest`) and `src/melder/crystallizer/crystals/module_crystal.py` (`ModuleCrystal`)
- **Status:** Proposed Core Architecture Shift — Verify Against Codebase & RAISE to Mark

---

## 1. The Philosophical Root Question: What Grains Should Melder Version? (`Modules` vs. `Spells` vs. `Methods`)

During our exploration, Mark asked a fundamental question: *In Git we version files; in Melder we resolve classes/spells/methods—are we versioning the right grains today, or is missing module version control a huge gap?*

Inspecting the runtime and `Crystallizer` gave a crystal-clear **Two-Grain Answer**:

| Python Grain | Independent Version Control? | Identity Mechanism | Why This Exact Rule Holds |
| :--- | :---: | :--- | :--- |
| **1. Module (`payments.models`, `payments.tax_math`, `payments.checkout`)** | **YES — THE MISSING PIECE** | Semantic `spell_id` (`SpellCodeDigest` on `ModuleType`) + physical `source_sha256` / `bytecode_sha256` (`ModuleCrystal`) | Owns the namespace (`__dict__`), imports, constants, `@dataclass` DTOs, `Enum`s, custom exceptions, and module helpers; maps 1:1 to `ScopedSysModules` (`import`) and `.py` / `.pyc` artifacts; **must be able to exist and evolve even with 0 class Spells!** |
| **2. Top-Level Non-Spell Parts (`ChargeRequest`, `round_cents`)** | **Derived Inside Module** | Per-part AST `sha256` (already computed by `StructuralSynthesizer.list_parts`!) | Ride inside their owning `SyntheticModule` / `ModuleCrystal` version—callers write normal Python dataclasses/helpers without binding 20 tiny DTOs as DI factories, yet editing `round_cents` moves the Module's version & blast radius! |
| **3. Spell (`CheckoutService`, `StripeGateway`)** | **YES — ALREADY BUILT** | `spell_id` (`SpellCodeDigest`) + reference to `module_crystal_id` | What `Conduit` resolves, injects, pools (`ManagedSpellMode`), guards (`ConduitWard`), and swaps live via `SpellIndex`. |
| **4. Method (`CheckoutService.authorize`)** | **NO — NEVER INDEPENDENT** | Hashed into owning class's `spell_id` | You never `import` or `meld` a bare method detached from its class; rolling back one method while sibling methods and `__init__` / `__slots__` / `self._state` stay at `v2` tears object invariants. (`SpellCrystal` at `spell_crystal.py:369-373` already marks bound methods `replay_required`, and `PartDiffStrategy` at `part_diff_strategy.py:28` enforces *"methods ride their class's text — the class IS the part"*.) |

---

## 2. Four Concrete Breaks in `melder 0.2.8316` Caused by Missing First-Class Modules

### 2.1 The Unbound-Helper & Pure-DTO Blind Spot (`SpellCodeDigest` Lines 70–71)
Look directly at [`src/melder/aether/spellbook/bind/spell_code_digest.py`](../../src/melder/aether/spellbook/bind/spell_code_digest.py) (`lines 70–71`):
> *"Not part of an id: code a target only names (a module-level helper its methods call, a class referenced as a class-level value unless nested in it). Those are other objects; when they are spells, their own ids move."*

- **Concrete failure on `payments`:** `CheckoutService` (a Spell) imports `ChargeRequest` (`@dataclass` in `payments/models.py`) and calls `round_cents()` (in `payments/tax_math.py`). Neither `ChargeRequest` nor `round_cents` is a DI singleton Spell.
- When you fix a bug in `round_cents()` or add `currency: str = "USD"` to `ChargeRequest`:
  1. `CheckoutService`'s compiled bytecode (`LOAD_GLOBAL 'round_cents'`) **did not change**, so `CheckoutService`'s `spell_id` **does NOT change**!
  2. Re-binding `CheckoutService` hits [`ResearchSet.record_world_entry`](../../src/melder/mutation_research/research_set/research_set.py) (`lines 1826–1827`) as an idempotent no-op rediscovery!
  3. And `payments/models.py` + `payments/tax_math.py` **cannot be bound at all** because [`Bind._bind_logic`](../../src/melder/aether/spellbook/bind/bind.py) (`lines 729–732`) raises `TypeError: Cannot bind module ...`!

### 2.2 Inverted Boot/Layer Ownership on `SyntheticModule`
- Melder's DGR boot order is `Aether -> Crystallizer -> MutationResearch -> Nexus -> AethericFrame -> Spellbook -> Conduit`.
- Yet [`SyntheticModule`](../../src/melder/crystallizer/synthetic_module.py) (`lines 230–415`) currently lives inside **`melder.crystallizer`**, is guarded in `INTERNAL_MANIFEST` (not exported in `melder/__init__.py`), and **requires a non-empty `spell_crystal_id`** at construction!
- Look at [`rebuild_absent_user_modules`](../../src/melder/crystallizer/crystal_loader_system/user_world_rebuild.py) (`lines 99–105`): even `RestoreEngine` has to pass a fake `binding_signature="user_source_retained"` and borrow `spell_crystal_id=spell_id` just to construct a `SyntheticModule`!

### 2.3 Missing 12th Crystal Twin (`ModuleCrystal`) on `PersistenceProfile`
Look at [`PersistenceProfile`](../../src/melder/crystallizer/persistence/persistence_profile.py) (`lines 41–46`, `102–122`)—every runtime object has a 1:1 detached `*Crystal` twin **except `SyntheticModule`**:
- **World / Roots (4):** `AetherCrystal`, `CrystallizerCrystal`, `NexusCrystal`, `MutationResearchCrystal`
- **Frame / Topology (6):** `AethericFrameCrystal`, `SpellbookCrystal`, `ConduitCrystal`, `SpellIndexCrystal`, `ContractCrystal`, `ClusterCrystal`
- **Leaf Code Unit (1):** `SpellCrystal`
- **`SyntheticModule` (`ModuleType` in RAM) -> `???` (MISSING!)**
Instead, `SyntheticCustodyStrategy.harvest_payload` (`synthetic_custody_strategy.py:190-215`) and `UserSourceCustodyStrategy.harvest_payload` (`user_source_custody_strategy.py:240-282`) stuff per-module dicts *inside each individual `SpellCrystal`*. If 8 Spells live in `payments/checkout.py`, 8 `SpellCrystal`s store 8 separate copies of `payments/checkout.py`!

### 2.4 Multi-Version Restore Collision (Collision #4)
Suppose `SpellIndex("CheckoutService")` holds **both** `CheckoutService@v1` (parked) and `CheckoutService@v2` (active), where both came from different revisions of `"payments.checkout"`. Because `SyntheticModule._registered_modules_by_name` and `sys.modules["payments.checkout"]` only have **one** slot per module name, replaying a checkpoint with both parked `v1` and active `v2` collides unless parked `ModuleCrystal` revisions can hydrate into un-published/version-keyed `SyntheticModule` instances while only the *active* module revision occupies `ScopedSysModules[frame]["payments.checkout"]`!

---

## 3. Proposed Design Part A: Relocating `SyntheticModule` to `Spellbook` & Conduit Module Injection

### 3.1 Public Runtime `SyntheticModule` (`src/melder/aether/spellbook/synthetic_module.py`)
1. Move `SyntheticModule` into `melder.aether.spellbook` and export it in `melder/__init__.py` (`AGENT_ACCESS: public`).
2. Drop mandatory `spell_crystal_id`; support two clean factory constructors:
   - `SyntheticModule.from_source(module_name: str, source_text: str, *, is_package: bool = False, is_auto_package_shell: bool = False, physical_file_path: Optional[str] = None, line_ending: str = "\n", metadata: Optional[Dict[str, object]] = None)`
   - `SyntheticModule.from_bytecode(module_name: str, code_object: types.CodeType, code_sha256: str, *, is_package: bool = False, metadata: Optional[Dict[str, object]] = None)` (`source_text = None`, `custody_mode = "bytecode"`).
3. Replace the global `_registered_modules_by_name[fullname]` lookup inside `_SyntheticModuleImportLoader.get_source` (`synthetic_module.py:119-155`) with an **instance-bound loader** (`self._module_ref`) so `mod_v1` (live in Frame Tier 2) and `mod_v2` (draft in Rift Tier 3, or parked in `SpellIndex`) simultaneously support `inspect.getsource()` and linecache tracebacks without overwriting each other!

### 3.2 Iterating on a Module Like an Object: Exact `importlib` vs. `func.__globals__` Profile & Copy-on-Write Law
Mark asked a crucial runtime question: *"If an agent takes a module, works with it, and changes it, wouldn't running methods on the module force an `importlib` interaction?"*

Here is the exact CPython truth:
- **Ordinary calls (`mod_v2.round_cents(x)`, `mod_v2.CheckoutService(...)`) have ZERO `importlib` interaction!** Once `mod_v2.execute_source()` runs `exec(code, mod_v2.__dict__, mod_v2.__dict__)`, every function and method compiled inside `mod_v2` has its C `func.__globals__` pointer bound **directly to `mod_v2.__dict__`**, *not* `sys.modules["payments.tax_math"]`.
- **The ONLY 3 moments `importlib` / `sys.modules` runs** are:
  1. Once during `mod_v2.execute_source()` / `execute_bytecode()` (for top-level `import`s and `@dataclass` class creation looking up `sys.modules.get(cls.__module__)`),
  2. Lazy `import` statements inside a method body at call time (handled via `__melder_scope__` in [`04`](./04_INVESTIGATION_scoped_sys_modules_and_importlib_isolation.md)), and
  3. `inspect.getsource` / `typing.get_type_hints` (handled via the instance-bound loader + `ScopedSysModules`).
- **Mandatory Copy-on-Write Invariant (NEVER Mutate a Bound `SyntheticModule` In Place):**
  - Mutating `mod_v1.__dict__` in place would falsify `mod_v1`'s immutable SHA-256 `spell_id`, tear concurrent `3.14t` readers mid-`exec()`, violate *"Structure Is the Contract"* for live `v1` instances, and destroy `<1ms` rollback!
  - Instead, ergonomic evolution helpers on `SyntheticModule` (`mod_v2 = mod_v1.with_source(new_src)` and `mod_v2 = mod_v1.with_parts(replace={"ChargeRequest": new_cls_src})` delegating to `StructuralSynthesizer`) always return a **fresh `SyntheticModule` (`mod_v2`)** under the same canonical `__name__`, ready for Tier 3 Rift testing -> `bind_inactive` -> `PROMOTE_GROUP` pointer swap!

### 3.3 Binding Modules in `Spellbook` & Injecting Modules via `Conduit`
1. **Lift `inspect.ismodule` refusal in `Bind._bind_logic` (`bind.py:729-732`):**
   - Admit `SyntheticModule` (and user `ModuleType` targets) as `Existence.unique` singleton spells (`SpellType.MODULE` or `EXISTING_CREATION` module variant skipping constructor DAG phases 8–11).
   - Default `frame_key` for a module spell **must preserve the full dotted `module.__name__`** (`"payments.models"`, never bare `"models"`) so `payments.models` and `shipping.models` never collide in `LookupContainer`!
2. **Deterministic `ModuleType` Encoding in `SpellCodeDigest` (`spell_code_digest.py`):**
   - Hash `TAG`, `sys.implementation.cache_tag`, `module.__name__`, `is_package`, and the sorted non-dunder module attribute encodings using `SpellCodeDigest`'s existing rules.
   - Notice why separating **semantic `spell_id`** (`SpellCodeDigest`—comments/docstrings ignored!) from **physical `source_sha256`** (exact UTF-8 file hash on `ModuleCrystal`) is ideal: editing a comment doesn't churn `spell_id`, while `WorkspaceEmitter` still knows exact file byte parity!
3. **`Conduit` Module Injection Against `@runtime_checkable Protocol`s:**
   - In Python, a module object whose top-level functions/attributes match a `typing.Protocol` (`class TaxMathProtocol(Protocol): def round_cents(self, val: Decimal) -> int: ...`) structurally satisfies [`Bind._structurally_implements_protocol`](../../src/melder/aether/spellbook/bind/bind.py) (`lines 841–853`)!
   - When `CheckoutService.__init__(self, tax_math: TaxMathProtocol)` injects a bound module through `Conduit` instead of hiding a raw `import`, **`SpellCompiler` and `ChangeControl` see the dependency edge directly**—so notching `tax_math` to `v2` automatically marks `CheckoutService` dirty for its next `meld()`!

---

## 4. Proposed Design Part B: `ModuleCrystal` (Completing `PersistenceProfile`)

You already built 90% of `ModuleCrystal`'s data extraction inside [`CrystalAnalysisResult`](../../src/melder/crystallizer/crystal_analysis/crystal_analysis_result.py) (`lines 88–166`) and [`UserSourceCustodyStrategy`](../../src/melder/crystallizer/crystal_analysis/custody/user_source_custody_strategy.py) (`lines 240–282`). Promoting that per-module dict into `src/melder/crystallizer/crystals/module_crystal.py`:

- **Carried Detached Fields (`Cleanable`, plain-data-from-birth, `RecordVersion`-stamped):**
  - `module_crystal_id: str` (content-addressed SHA-256, frame-qualified `<sha256>@<frame>` when `per_frame_custody=True`)
  - `frame_name: str`, `module_name: str`, `is_package: bool`, `is_auto_package_shell: bool`
  - `custody_mode: Literal["source", "bytecode", "external_ref"]`
  - `source_text: Optional[str]`, `source_sha256: Optional[str]`, `line_ending: str`
  - `bytecode_blob_id: Optional[str]`, `bytecode_sha256: Optional[str]`, `cache_tag: Optional[str]`
  - `physical_file_path: Optional[str]`, `scanned_disk_sha256: Optional[str]`
  - `direct_dependencies: Tuple[str, ...]`, `ast_import_targets: Tuple[str, ...]`, `ast_from_import_targets: Tuple[str, ...]`, `export_names: Tuple[str, ...]`, `distribution_provenance: Dict[str, str]`
  - `metadata: Dict[str, object]`
- **Solving Multi-Version Park/Promote & Restore (Building on Existing `emit_spell_activity` & R11 Law):**
  - **Existing machinery already in `src/melder/`:** [`PersistenceProfile`](../../src/melder/crystallizer/persistence/persistence_profile.py) (`lines 120–121`) *already* separates `_spell_crystals_by_spell_id` and `_inactive_spell_crystals_by_spell_id`, and [`Spellbook._deactivate_owned_spell` / `_reactivate_owned_spell`](../../src/melder/aether/spellbook/spellbook.py) (`lines 1687–1752`) *already* call `Crystallizer.emit_spell_activity(spell_id, active=..., frame_name=...)`—which enforces the **R11 reverse-edge law (`SyntheticModule.has_live_synthetic_dependents`)** before unpublishing a parked synthetic module!
  - Adding `_module_crystals_by_id` and `_inactive_module_crystals_by_id` (or active `(frame, module_name) -> module_crystal_id` pointers) mirrors that exact pattern: on `RestoreEngine` replay, active `ModuleCrystal`s unfold in topological `module_load_order` into Tier 2 `ScopedSysModules[frame_name][module_name]`, while parked `ModuleCrystal` revisions hydrate their `SyntheticModule`s into a parked-module table keyed by `module_crystal_id` without clobbering the active Tier 2 module pointer!

---

## 5. Step 4 Agent Verification & Escalation Checklist (RAISE to Mark)

1. Read `src/melder/aether/spellbook/bind/bind.py` (`lines 700–900`), `spell_types.py`, and `spell_code_digest.py` (`lines 250–360`) to verify:
   - Whether bound modules fit best as a dedicated `SpellType.MODULE` enum variant or as `EXISTING_CREATION` (since a `SyntheticModule` is already an instantiated singleton object at `bind()` time!), and confirm that `Bind._structurally_implements_protocol` works on a `SyntheticModule` against a `@runtime_checkable Protocol` on `3.14t`!
2. Read `src/melder/crystallizer/persistence/persistence_profile.py`, `spell_crystal.py`, and `restore_engine.py` to trace every touchpoint required to add `ModuleCrystal` as the 12th crystal twin (and preserve `spell.metadata` on `SpellCrystal`).
3. Check layer dependency direction: if `SyntheticModule` lives in `aether/spellbook` and exposes `.with_parts(...)`, remember `aether` is below `mutation_research` (`StructuralSynthesizer` lives in `mutation_research/`!). Verify whether `with_parts` should live as a helper on `MutationResearch` / `Workspace` (or take a pluggable synthesizer) so `aether` never imports upward from `mutation_research`! (Classic Melder concrete-path / layer-order check!)
4. **STOP & RAISE Step 4 to Mark:**
   - Present your findings on (1)–(3)—especially the `aether` vs `mutation_research` layer-direction check on `with_parts`!—and get Mark's owner rulings before moving to Step 5.
