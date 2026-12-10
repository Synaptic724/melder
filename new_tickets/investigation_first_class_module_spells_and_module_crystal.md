# Investigation: First-Class Module Spells (`SyntheticModule` in `Spellbook`), Conduit Module Injection, and `ModuleCrystal`

- **Type:** Investigation / Architecture Spike
- **Status:** Proposed
- **Target Runtime:** Python 3.14+ free-threading (`3.14t`) · Melder (`Aether` / `Spellbook` / `Conduit` / `Crystallizer`)
- **Companion Investigations:**
  - [`investigation_scoped_sys_modules.md`](./investigation_scoped_sys_modules.md)
  - [`investigation_grouped_notch_promotion_transactions.md`](./investigation_grouped_notch_promotion_transactions.md)

> [!IMPORTANT]
> **Core Architectural Shift:** Right now, Melder versions and resolves **Spells** (classes, functions, instances) while treating **Modules** as second-class custody passengers inside `SpellCrystal`—and [`Bind._bind_logic`](../src/melder/aether/spellbook/bind/bind.py) explicitly rejects `ModuleType` targets. Moving [`SyntheticModule`](../src/melder/crystallizer/synthetic_module.py) up into the `Aether` / `Spellbook` runtime layer, allowing modules to be bound/versioned/injected through `Conduit`, and pairing `SyntheticModule` with a detached `ModuleCrystal` in `Crystallizer` unifies module management and spell management under one mental model.

---

## 1. Why This Investigation Is Important (Current Gaps Uncovered)

Inspecting how modules, spells, and non-spell Python code interact in `melder 0.2.8316` surfaced four tightly related gaps:

### 1.1 Inverted Boot/Ownership Direction on `SyntheticModule`
- Today, [`SyntheticModule`](../src/melder/crystallizer/synthetic_module.py) lives inside `melder.crystallizer`, is guarded in `INTERNAL_MANIFEST`, and **requires a non-empty `spell_crystal_id`** at construction (`SyntheticModule.__init__`).
- In Melder's DGR boot order (`Aether -> Crystallizer -> MutationResearch -> Nexus -> AethericFrame -> Spellbook -> Conduit`), live runtime objects belong in `Aether` / `Spellbook` (usable even when `Crystallizer` persistence is completely inactive), while `Crystallizer` owns detached `*Crystal` twins.
- Even [`rebuild_absent_user_modules`](../src/melder/crystallizer/crystal_loader_system/user_world_rebuild.py) currently has to pass a placeholder `binding_signature="user_source_retained"` and borrow a `spell_id` just to instantiate `SyntheticModule`.

### 1.2 The Unbound-Helper & Pure-Python Module Blind Spot
- Look at [`SpellCodeDigest` (lines 70–71)](../src/melder/aether/spellbook/bind/spell_code_digest.py):
  > *"Not part of an id: code a target only names (a module-level helper its methods call, a class referenced as a class-level value unless nested in it). Those are other objects; when they are spells, their own ids move."*
- In real Python applications, many files (`models.py`, `dto.py`, `exceptions.py`, `constants.py`, `math_helpers.py`) contain `@dataclass` DTOs, Pydantic models, `Enum`s, constants, and private helper functions (`_calculate_tax()`) that are **never** individually DI-bound as factory spells.
- When an agent edits `_calculate_tax()` or adds a field to `OrderDTO`, any bound `OrderService` that calls/imports them keeps the **exact same `spell_id`** (`LOAD_GLOBAL` bytecode did not change), so [`ResearchSet.record_world_entry`](../src/melder/mutation_research/research_set/research_set.py) treats re-binding `OrderService` as an idempotent no-op rediscovery—and a pure `models.py` with zero Spells has no `SpellIndex` or `ResearchLane` at all.

### 1.3 Missing `ModuleCrystal` Twin in `PersistenceProfile`
- Every other runtime concept in [`PersistenceProfile`](../src/melder/crystallizer/persistence/persistence_profile.py) has a 1:1 twin (`AethericFrame <-> AethericFrameCrystal`, `Spellbook <-> SpellbookCrystal`, `Conduit <-> ConduitCrystal`, `SpellIndex <-> SpellIndexCrystal`, `Spell <-> SpellCrystal`).
- `SyntheticModule` currently has **no `ModuleCrystal`**. Instead, [`CrystalAnalysisResult`](../src/melder/crystallizer/crystal_analysis/crystal_analysis_result.py) stuffs per-module source payloads inside each `SpellCrystal`. If 8 Spells live in `app/orders.py`, 8 `SpellCrystal`s duplicate `app/orders.py` at different points in time.

### 1.4 Modules Cannot Be Resolved or Injected via `Conduit`
- [`Bind._bind_logic` (lines 729–732)](../src/melder/aether/spellbook/bind/bind.py) currently raises `TypeError: Cannot bind module ...`.
- Lifting this restriction for managed modules allows modules to participate directly in `SpellIndex` versioning, `ConduitWard` access control, `Protocol` contract checking, `SpellCompiler` dependency tracking, and `MutationResearch` lanes without inventing a parallel set of module-only registries.

---

## 2. Proposed Architecture: Unified Module Spells + `ModuleCrystal`

```mermaid
flowchart LR
    subgraph Runtime["Aether / Spellbook / Conduit (Live Runtime)"]
        SM["SyntheticModule (ModuleType)\nLive namespace + Copy-on-Write evolution"]
        MSpell["Spell (Module / Existing Creation)\nExistence.unique + Protocol support"]
        SIdx["SpellIndex\nStages mod_v1, mod_v2; notches active"]
        SSM["ScopedSysModules\nTier 2 Frame / Tier 3 Rift"]
        SM --> MSpell --> SIdx
        SIdx <-->|"sync active pointer"| SSM
    end

    subgraph Record["Crystallizer / MutationResearch (The Record)"]
        MC["ModuleCrystal\nKeyed by module_sha256\n(source, path, AST imports/exports)"]
        SC["SpellCrystal\nReferences module_crystal_id"]
        RL["ResearchLane / ResearchNode\nTracks module & spell versions"]
    end

    SM -.->|"emits when active"| MC
    MSpell -.->|"emits"| SC
    SC -->|"points to"| MC
    SIdx -.->|"notches recorded in"| RL
```

### 2.1 Move `SyntheticModule` to `Aether` / `Spellbook`
- Relocate `SyntheticModule` out of `melder.crystallizer` into the `aether` / `spellbook` layer and expose it as a public runtime building block (`AGENT_ACCESS: public`, decoupled from `spell_crystal_id`).
- Replace the process-global `_registered_modules_by_name[fullname]` lookup in `_SyntheticModuleImportLoader.get_source` with an **instance-bound loader** + `__melder_scope__` metadata so `mod_v1` (live in Frame) and `mod_v2` (draft in Rift) can coexist simultaneously with full `inspect.getsource()` and traceback support.

### 2.2 Allow Modules in `Spellbook.bind` & `Conduit` Injection
- Add a deterministic `ModuleType` / `SyntheticModule` encoding rule to [`SpellCodeDigest`](../src/melder/aether/spellbook/bind/spell_code_digest.py) (digesting the module's code/namespace or `source_sha256`).
- Treat bound modules as `Existence.unique` singleton spells (either via `EXISTING_CREATION*` or a dedicated `MODULE*` `SpellType` family that skips constructor DAG phases 8–11).
- **DI Injection & Protocol Contracts:** In Python, a module whose top-level functions/classes match a `typing.Protocol` structurally satisfies [`Bind._structurally_implements_protocol`](../src/melder/aether/spellbook/bind/bind.py). Services can inject a module directly (`def __init__(self, pricing: PricingModuleProtocol):`), which makes the module dependency **visible to `SpellCompiler` and `ChangeControl` dirty-root tracking**—something raw `import` statements never gave the DI graph.

### 2.3 Iterating on a Module Like an Object: Copy-on-Write Evolution & `importlib` Boundaries
Agents should be able to inspect and evolve a `SyntheticModule` ergonomically (`mod.parts()`, `mod.part("OrderDTO")`, `mod_v2 = mod.with_parts(replace={"OrderDTO": new_code})` backed by [`StructuralSynthesizer`](../src/melder/mutation_research/synthesis/structural_synthesizer.py)).

- **Critical Invariant — Copy-on-Write, Never In-Place `mod.__dict__` Mutation:**
  - Mutating an already-bound `SyntheticModule` in place would invalidate its immutable `spell_id`, cause free-threaded `3.14t` reader tearing mid-`exec()`, and destroy instant `SpellIndex` rollback.
  - Instead, evolution methods return a **fresh `SyntheticModule` (`mod_v2`)** with a new `spell_id`, staged into the same `SpellIndex` (`bind_inactive`) and tested inside the Rift before notching.
- **Exact `importlib` Interaction Profile:**
  - **Ordinary calls (`mod_v2.calc_tax()`, `mod_v2.OrderDTO(...)`) do NOT touch `importlib`:** Once `mod_v2.execute_source()` runs, every function/method inside `mod_v2` has `func.__globals__` bound directly by C pointer to `mod_v2.__dict__`.
  - **The only 3 moments `importlib` / `sys.modules` runs** are: (1) top-level `import`s and `@dataclass` creation during `mod_v2.execute_source()`, (2) lazy `import` statements inside a method body at call time, and (3) `inspect.getsource` / `typing.get_type_hints`. Pairing `SyntheticModule` with [`ScopedSysModules`](./investigation_scoped_sys_modules.md) keeps all three isolated to the Rift's Tier 3 overlay until promotion, where promotion is a zero-re-exec pointer swap.

### 2.4 Add `ModuleCrystal` as `SyntheticModule`'s Detached Persistence Twin
- Promote the per-module fields already harvested by [`CrystalAnalysisResult`](../src/melder/crystallizer/crystal_analysis/crystal_analysis_result.py) and [`UserSourceCustodyStrategy`](../src/melder/crystallizer/crystal_analysis/custody/user_source_custody_strategy.py) (`module_name`, `module_kind`, `source_text`, `source_sha256`, `module_path`, `is_package`, `direct_dependencies`, `ast_import_targets`, `export_surfaces`) into a first-class `ModuleCrystal` on `PersistenceProfile`.
- `SpellCrystal`s whose targets live in that module reference `module_crystal_id` instead of duplicating source text, and pure non-spell modules (`models.py`, `__init__.py`) persist cleanly with zero class/function spells required.

---

## 3. Open Questions to Validate During Spike

1. **`SpellCodeDigest` rule for `ModuleType`:** Should a bound `SyntheticModule`'s `spell_id` hash its normalized AST/bytecode semantics (matching class/function spells where comments/docstrings do not move the ID) while `ModuleCrystal.source_sha256` hashes exact UTF-8 source text for disk-drift checks? *(Separating semantic `spell_id` from physical `source_sha256` preserves Melder's docstring-insensitivity rule while keeping exact file-emit fidelity.)*
2. **Lookup addressing for bound modules:** Because [`SpellInputUtils.normalize_frame_key`](../src/melder/utilities/helpers/general_helpers.py) normalizes bare names to lowercase, dotted module names (`app.models` vs. `billing.models`) should preserve full canonical `module.__name__` (`"app.models"`) as their default lookup key so subpackage leaf names (`models`, `utils`, `__init__`) never collide in `LookupContainer`.
3. **Method grain confirmation:** Confirm as a permanent invariant that **methods are never versioned independently** of their owning class/module—class/function spells and module spells are the only two versioned runtime grains.
