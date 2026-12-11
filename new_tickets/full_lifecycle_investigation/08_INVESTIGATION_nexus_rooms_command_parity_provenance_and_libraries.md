# Investigation 08: `CodegenCommandSystem` Lifecycle Completion, Provenance Metadata Continuity, Codegen ACL / Disposal / PEP 649 Seams, & Cypher Graph Export

- **Parent Epic:** [`00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md`](./00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md)
- **Verification Step:** Step 7 (Audit `CodegenCommandSystem`, `RiftSpaceType` Boundaries, `RiftMemorySystem`, `FrameACLCodegenBuilder`, `Conduit.bind` Disposal Parity, & `ProtocolCrafter` -> RAISE to Mark)
- **Status:** Proposed Investigation & Surface Alignment — Verify Against Codebase & RAISE to Mark

---

## 1. Respecting the 3-Posture `RiftSpaceType` Boundary While Completing `CodegenCommandSystem`

> [!IMPORTANT]
> **Owner Architectural Clarification (`CapabilityCommandSystem` Is NOT Codegen):**
> Inspecting [`RiftSpaceType`](../../src/melder/nexus/configuration/rift_space_type.py) (`lines 11–64`), [`CommandSystem`](../../src/melder/nexus/rift/command_system/command_system.py) (`lines 87–102`), [`CapabilityCommandSystem`](../../src/melder/nexus/rift/command_system/capability_command_system.py) (`lines 28–48`), and [`CompiledFrameACLAccessSurface`](../../src/melder/nexus/acl/frame_acl_compiled_access_surface.py) (`lines 74–81`) confirms Melder's strict, deliberate 3-room separation:
> - **`static` (`StaticCommandSystem`):** Live-only observation and reuse-only `meld_existing_spell(...)`; zero construction, zero topology mutation, zero codegen.
> - **`capability` (`CapabilityCommandSystem`):** Exposes **only the chosen runtime items** curated via `FrameACLCommandBuilder` (`_visible_conduit_ids`, `_enabled_conduit_ids`, `_enabled_spell_index_ids`, member rules) so a runtime caller can `meld(...)` and operate/wire those selected capabilities, carrying the 21 research **reads only**—**it is deliberately NOT meant for codegen, staging new code, synthesis, or workspace emission!**
> - **`codegen` (`CodegenCommandSystem`):** Deliberately does *not* inherit `CapabilityCommandSystem`; instead it pairs a slim runtime-helper list with `CodegenSystem` (`validate_codegen`, `execute_codegen`, `materialize_codegen`) and the **full** research family (preview, synthesis, lanes, compositions), emitting full-source accountability records into `RiftMemorySystem`.

### Where `CodegenCommandSystem` Alone Stops Halfway Today
Within **`CodegenCommandSystem`** specifically (see [`codegen_command_system.py:81-146`](../../src/melder/nexus/rift/command_system/codegen_command_system.py) and [`36_an_agent_builds_a_working_system.py:156-175`](../../UX_and_AIX_experiences/04_expert/36_an_agent_builds_a_working_system.py)):
1. **The 5-step authoring loop drops out of `CodegenCommandSystem` after step 2:**
   - Steps 1–2 (`validate_codegen` -> `materialize_codegen`) are mediated room commands, **but steps 3–5 (`bind` / `bind_inactive` -> rehearse -> `notch_spell` / `notch_spells`) have no mediated commands on `CodegenCommandSystem`!**
2. **Four Concrete Consequences Inside `CodegenRiftSpace` Today:**
   - **Consequence A (Raw `Conduit` smuggling inside `execute_codegen`):** Codegen callers must fetch a raw `Conduit` (`conduit = command.get_conduit_by_name("root"); conduit.bind(...)`), where—as noted in [`docs/expert/codegen.md`](../../docs/expert/codegen.md) (`lines 77–82`, `GitHub #338`)—projection rules aren't enforced on returned handles.
   - **Consequence B (Stale Rift `FrameViewer` & command projections):** Binding or notching directly on a raw `Conduit` inside `execute_codegen` leaves the Rift's `FrameViewer` and command projections **stale** (`rift.refresh_runtime_projections(...)` is hidden from room globals at `codegen_room_objects_strategy.py:120-124`).
   - **Consequence C (Inline `execute_codegen` classes land in `builtins` and lose source custody):** [`CodegenNamespaceBuilder`](../../src/melder/nexus/rift/codegen_system/namespace/codegen_namespace_builder.py) (`lines 206–255`) leaves `"__name__"` unset in `globals_dict`, so inline classes get `cls.__module__ == "builtins"` -> `SpellCrystal` (`spell_crystal.py:378-416`) classifies them as `"unknown"` with **zero source saved** (verified in Probe 1, [`12_EMPIRICAL_PROBE_SUITE`](./12_EMPIRICAL_PROBE_SUITE_python_314t_findings_and_repro_harness.md)).
   - **Consequence D (`CommandCatalog` JSON tool boundary vs raw Python return values):** [`CommandCatalog`](../../src/melder/nexus/rift/command_system/command_catalog.py) (`lines 479–546`) auto-generates JSON Schema `tool_definitions()` and `run_command()`, while [`docs/expert/agent-rooms.md`](../../docs/expert/agent-rooms.md) (`lines 59–61`) notes that external JSON tool callers need `Workstation` slot keys/IDs rather than unserializable Python object returns.

### Proposed Surgical Additions (Strictly on `CodegenCommandSystem` ONLY!)
Keeping `CapabilityCommandSystem` untouched (strictly curated runtime items + research reads), adding thin mediated verbs on **`CodegenCommandSystem`** closes the authoring loop and auto-generates `CommandCatalog` tool schemas:
- `define_or_update_module(module_name, source_text, ...)` -> creates/evolves a copy-on-write `SyntheticModule` in the Rift's Tier 3 `ScopedSysModules` (eliminating `materialize_codegen`'s create-once wall and the `builtins` inline trap).
- `stage_spell` / `bind_inactive(...)` and `promote_spells` / `notch_spells(...)` -> runs `PROMOTE_GROUP` and **automatically refreshes the Rift's runtime projections**.
- `export_rift_overlay(scratch_dir)` and `emit_workspace(...)` -> exposes `WorkspaceEmitter` (`10`) to codegen-authorized callers.

---

## 2. End-to-End Provenance & Audit Metadata Continuity

During our exploration, Mark challenged whether Melder actually logs version changes and tool attestations (`pytest` verdicts, `pyright` checks, `actor_id`, `ticket_id`, `reason`) end-to-end. Re-reading the actual code showed **Melder already built 85% of the metadata infrastructure, and drops it at 3 narrow seams**:

### What Already Exists (Do NOT Reinvent):
1. **[`RiftMemorySystem`](../../src/melder/nexus/rift/rift_space/memory_system/rift_memory_system.py) (`lines 61–119`, `221–250`) + [`RiftEventSystem`](../../src/melder/nexus/rift/rift_space/event_system/rift_event_system.py) + [`CodegenMonitor`](../../src/melder/nexus/rift/codegen_system/observability/codegen_monitor.py):** Already sequence `step_counter` and `epoch_counter`, store `task_name`, `activity_name`, `mission_name`, `agent_name`, `agent_id`, and `metadata`, and emit full-source `RiftMemory` records on every `validate_codegen`, `execute_codegen`, and `materialize_codegen`!
2. **[`Spell.__init__`](../../src/melder/aether/spellbook/spell.py) (`line 389`) & [`scan_bind`](../../src/melder/aether/spellbook/bind/scan.py) (`line 497`):** Already accept arbitrary `**kwargs` into `spell.metadata`!
3. **[`ResearchNode`](../../src/melder/mutation_research/research_set/research_node.py) (`lines 80–90`) & [`TransitionEntry`](../../src/melder/mutation_research/research_set/transition_entry.py) (`lines 155–167`):** Already define `author` / `actor`, `reason`, and `metadata` fields!
4. **[`AssetManagementSystem`](../../src/melder/crystallizer/asset_management/asset_management_system.py) (`lines 228–246`):** Only FIFO-caps the local cache folder; unbounded history is already delegated cleanly to `ExternalPersistenceManager`.

### The 3 Exact Drops to Fix (+ Failed-Promotion Journaling Question):
1. **Drop 1 — [`SpellCrystal`](../../src/melder/crystallizer/crystals/spell_crystal.py) (`lines 126–162`):** Never captures `spell.metadata` into `__slots__` or `to_cached_item()`, so tool/audit metadata on a `Spell` vanishes across checkpoint/formation save & restore!
2. **Drop 2 — [`Conduit.notch_spell`](../../src/melder/aether/conduit/conduit.py) (`lines 5836–5843`) & `Spellbook._notch_spell` (`spellbook.py:4318-4321`):** Accept no `actor`, `reason`, or `metadata` kwargs, passing `None` into `_record_research_promotion`!
3. **Drop 3 — `RiftMemorySystem` -> `MutationResearch` Bridge:** When a bind or notch command runs from inside a `RiftSpace`, default `actor` (`agent_id` / `agent_name`) and room context (`task_name`, `mission_name`, `epoch_counter`, `step_counter`) from `RiftMemorySystem` when not explicitly overridden by the caller!
4. **Bonus Investigation Question (`ResearchJournal` window & refused promotions):** `MutationResearchCrystal` currently snapshots a bounded recent window of `ResearchJournal`, and refused `_check_notched_version` attempts leave no failure entry in `ResearchSet`. Verify whether refused `PROMOTE_GROUP` attempts should optionally record a `refused_transition` event in `RiftEventSystem` / `ResearchJournal` so external actors don't repeat a failed change blindly!

---

## 3. Codegen Import ACLs, `Conduit.bind` Disposal Parity, Python 3.14 PEP 649 Signatures, & `ProtocolCrafter`

1. **`import melder` in `permissive` vs. Existing `FrameACLCodegenBuilder.allow_import_module_roots`:**
   - **What ALREADY exists (verified in [`frame_acl_codegen_builder.py:332-380`](../../src/melder/nexus/acl/builder/frame_acl_codegen_builder.py)):** `FrameACLCodegenBuilder` *already* provides fluent `.use_profile("hybrid").allow_import_module_roots("melder", "pydantic", "httpx").allow_materialize_module_roots("payments")`! Callers do **not** need a new third-party library allowlist mechanism—it is already built!
   - **The single preset question (`stdlib_import_sets.py:52-96`):** Built-in `permissive` admits `subprocess`, `os`, `socket`, and `importlib` by default while omitting `"melder"` (`Probe 2` in `12`). Confirm with Mark whether `permissive` omitting `"melder"` is intentional (requiring explicit `.allow_import_module_roots("melder")`) or should be added to `permissive` while keeping `"melder"` in `PROTECTED_GENERATION_MODULE_ROOTS`.
2. **`Bind` Disposal Contract (`bind.py:691-701`) vs. Missing `disposal_method_names` on `Conduit.bind` / `Conduit.bind_inactive`:**
   - **Verified in `bind.py:691-701`:** `Bind` **already** supports inherited MRO callables for `disposal_method_names` (*"Retain declared profile methods and requested inherited callables, respecting the first class declaration in Python's MRO. Non-callable shadows and hidden dunders remain excluded"*—so inherited `.close()` works natively, while dunder `__exit__` is excluded).
   - **Signature asymmetry uncovered (`spellbook.py:7169-7185` vs `conduit.py`):** `Spellbook.bind` and `Spellbook.bind_inactive` accept `disposal_method_names: Sequence[str] | None = None`, whereas **`Conduit.bind` and `Conduit.bind_inactive` omit `disposal_method_names` from their signatures**! Confirm with Mark whether `Conduit.bind` / `Conduit.bind_inactive` should forward `disposal_method_names` for parity.
3. **Python 3.14 PEP 649 (`annotationlib` / `__annotate__`) Forward-Ref Subtlety (Verified Live on `Spellbook.bind`!):**
   - On `Python 3.14.7t`, calling `inspect.signature(md.Spellbook.bind)` with default `Format.VALUE` raises `NameError: name 'ManagedSpellMode' is not defined` (`spellbook.py:7180`) because `ManagedSpellMode` is imported inside `if TYPE_CHECKING:` without `from __future__ import annotations`, and PEP 649 evaluates `__annotate__` eagerly on `Format.VALUE`! Passing `annotation_format=annotationlib.Format.FORWARDREF` succeeds cleanly.
   - **Impact:** Verify that `CommandCatalog`, `ProtocolCrafter`, `SpellExaminer`, and `WiringGenerator` all use `annotationlib.Format.FORWARDREF` (and check whether `Spellbook.bind` / `bind_inactive` want `from __future__ import annotations` so external user callers running plain `inspect.signature(md.Spellbook.bind)` don't hit `NameError`!).
4. **Config / Secret Hashing Awareness on Bound Existing Instances:**
   - Look at [`SpellCodeDigest`](../../src/melder/aether/spellbook/bind/spell_code_digest.py) (`line 51`): for a bound existing object instance (`book.bind(spell=settings_obj)`), `SpellCodeDigest` walks and hashes the object's live attribute data, and `Crystallizer` snapshots detached values. Env-backed secrets should be read inside provider callables at `meld()` time rather than bound as plaintext existing instances.
5. **`ProtocolCrafter` In-Memory `SyntheticModule` Seam:**
   - [`ProtocolCrafter`](../../src/melder/utilities/ai_native_support_tools/protocol_crafter.py) (`lines 22–86`) already crafts `@runtime_checkable Protocol` blocks in memory (`craft_protocol_code`—verified working even on pure bytecode classes!) and updates bounded regions in disk files (`write_protocol_module_from_source_file`). Factoring its bounded-region string replacer to accept `(existing_module_source: str, target: Any) -> str` makes maintaining `payments/ports.py` inside a Rift zero-disk!

---

## 4. Zero-Dependency Property-Graph / Cypher Export Seam (Supporting External Actor Radar)

Mark highlighted a high-leverage goal for his external actor system (`MelderOps` + Cypher DB): instead of an agent burning thousands of tokens chaining 30 narrow `FrameViewer` calls, `MelderOps` wants to query a **Cypher property graph** (e.g., Kùzu, Memgraph, FalkorDB, Neo4j) for 1-hop context packing, pre-commit blast radius, bypassed-DI detection (`Module A` directly importing concrete `Spell B` instead of its `Protocol`!), and disjoint parallel task sharding.

**Keeping Guardrail 1 intact (Melder core stays 100% zero-DB-dependency and owns zero actor logic):**
- Verify whether Melder already exposes 100% of the raw facts needed across `FrameViewer`, `PersistenceProfile` (`ModuleCrystal` + `SpellCrystal` + `ConduitCrystal` + `ContractCrystal`), and `MutationResearch`, **or** whether adding one tiny plain-dict export verb—e.g., `FrameViewer.export_property_graph()` returning `{"nodes": [...], "edges": [...]}` covering:
  1. `(:Module)-[:DEFINES]->(:Class | :Function | :Protocol)` & `(:Module)-[:IMPORTS]->(:Module)`
  2. `(:SpellIndex)-[:SELECTED | :PARKED]->(:Spell)-[:INJECTS {param}]->(:SpellIndex | :Protocol)`
  3. `(:Conduit)-[:HOLDS_LIVE {count}]->(:Spell)`
  4. `(:Module)-[:USES_DISTRIBUTION]->(:Distribution {name, version})`
  gives external Cypher adapters a single O(V+E) bulk/delta feed!

---

## 5. Step 7 Agent Verification & Escalation Checklist (RAISE to Mark)

1. Audit `CodegenCommandSystem` (`codegen_command_system.py`), `CommandCatalog`, and `Workstation` to confirm the exact minimal set of **codegen-only** room commands needed for full stage -> rehearse -> `notch_spells` -> emit parity (keeping `CapabilityCommandSystem` strictly untouched as non-codegen curated runtime exposure!).
2. Audit `SpellCrystal`, `Conduit.notch_spell`, `Spellbook._notch_spell`, `RiftMemorySystem`, and `MutationResearchCrystal` to verify all 3 metadata drops.
3. Audit `Conduit.bind` / `Conduit.bind_inactive` vs `Spellbook.bind` / `Spellbook.bind_inactive` (`disposal_method_names` parity) and check `inspect.signature` PEP 649 `Format.FORWARDREF` usage across `Spellbook` and `CommandCatalog`.
4. **STOP & RAISE Step 7 to Mark:** Present your verified findings on Sections 1–4 and get Mark's owner decisions on:
   - Adding staging / `notch_spells` / workspace commands onto `CodegenCommandSystem` (confirming zero codegen creep into `CapabilityCommandSystem`).
   - Whether `"melder"` stays opt-in via `FrameACLCodegenBuilder.allow_import_module_roots("melder")` or joins `PERMISSIVE_IMPORT_MODULE_ROOTS`.
   - Adding `disposal_method_names` forwarding to `Conduit.bind` / `Conduit.bind_inactive` and `from __future__ import annotations` (or runtime `ManagedSpellMode` import) on `spellbook.py` / `conduit.py` for `inspect.signature` callers.
   - Whether a plain-dict `export_property_graph()` helper on `FrameViewer` / `Crystallizer` would accelerate his external Cypher + actor stack.
