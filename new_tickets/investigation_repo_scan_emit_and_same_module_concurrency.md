# Investigation: Repo Scan / OS Emit Bootstrap and Same-Module Multi-Agent Concurrency

- **Type:** Investigation / Architecture Spike
- **Status:** Proposed
- **Target Runtime:** Python 3.14+ free-threading (`3.14t`) · Melder (`Spellbook.scan` / `Crystallizer` / `MutationResearch`) + `MelderOps`
- **Companion Investigations:**
  - [`investigation_first_class_module_spells_and_module_crystal.md`](./investigation_first_class_module_spells_and_module_crystal.md)
  - [`investigation_grouped_notch_promotion_transactions.md`](./investigation_grouped_notch_promotion_transactions.md)
  - [`investigation_scoped_sys_modules.md`](./investigation_scoped_sys_modules.md)

> [!IMPORTANT]
> **Division of Responsibility:** Melder provides the **runtime environment, module/spell custody, AST part-diff/synthesis primitives, and atomic promotion transactions**. Multi-agent task routing and module/class leasing belong in **`MelderOps` (the external actor/communication layer)** so Melder stays fast and simple instead of turning into a line-merge Git clone.

---

## 1. Repo Scan <-> Runtime Environment <-> OS Emit Lifecycle

To work against an existing repository (or emit an in-memory built system out to disk), Melder needs an explicit environment + repository bootstrap loop.

### 1.1 What Already Exists in the Kernel Today
- **[`Scan.scan_module`](../src/melder/aether/spellbook/bind/scan.py):** Intentionally scans **one** already-imported `ModuleType` (no recursive directory walk) and binds only objects carrying `@scan_bind` in their own `__dict__` (rejecting re-exports).
- **[`UserSourceCustodyStrategy`](../src/melder/crystallizer/crystal_analysis/custody/user_source_custody_strategy.py):** Already implements the exact `(user_root_paths, environment_root_paths)` boundary ("the environment wins", automatically excluding `.venv`, `site-packages`, and `dist-packages` even when nested inside the repo root) and harvests `{source_text, source_sha256, module_path, is_package}`.
- **[`SyntheticModule.set_materialization_location`](../src/melder/crystallizer/synthetic_module.py):** Already stores `(physical_file_path, materialized_directory_path)` on a live module, ready to drive OS file emission.

### 1.2 Proposed Repo Bootstrap & Emit Pipeline
1. **Environment + Root Binding (`(python_env, repo_root)`):**
   Initialize a workspace/Frame pointed at `user_root_paths=(repo_root,)` and the active interpreter's `environment_root_paths`.
2. **Repo Discovery -> Module Hydration -> Optional Graph Index:**
   Walk `.py` files under `repo_root` (excluding environment roots and ignored dirs) in topological load order:
   - Hydrate each module into the Frame's `ScopedSysModules` + `ModuleCrystal` with its relative `physical_file_path` attached (even if the module has zero `@scan_bind` declarations).
   - Run `Spellbook.scan(module)` on modules containing `@scan_bind` targets.
   - Optionally project `(Module)-[:DEFINES]->(Class|Function)` and import/DI edges into `MelderOps`'s external graph index (e.g., Cypher) for agent navigation.
3. **Controlled OS Emission on Promotion:**
   When a Grouped Notch / Promotion Transaction commits in the Frame (or at an explicit checkpoint), any `SyntheticModule` / `ModuleCrystal` whose `source_sha256` differs from its recorded disk hash atomically writes `source_text` back to its relative `physical_file_path`.

---

## 2. Impact Analysis: What Happens When 2 Agents Change a Class in the Same Module?

Because Python imports, `SyntheticModule` custody, and `.py` files on disk are **module-grain** (`app/orders.py`), while `SpellIndex` DI resolution is **class/function-grain** (`OrderService`), *"2 agents changing a class in the same module"* splits into two distinct runtime scenarios:

```mermaid
flowchart TD
    Start["2 Agents in Separate Rifts Target app/orders.py"] --> Split{"Same Class or Different Classes?"}
    Split -->|"Case A: Agent 1 edits ClassA,\nAgent 2 edits ClassB"| CaseA["Module-Grain False Sharing"]
    Split -->|"Case B: Both Agent 1 & Agent 2\nedit ClassA"| CaseB["Class-Grain Semantic Conflict"]

    CaseA --> DraftA["Drafting: Isolated in Tier 3 Rift ScopedSysModules (Zero interference)"]
    DraftA --> PromoteA{"How Promotion Reconciles"}
    PromoteA -->|"Naive whole-module overwrite"| BugA["Lost Update + Split-Brain\n(SpellIndex holds ClassA_v2, module/disk reverts to ClassA_v1)"]
    PromoteA -->|"Part-scoped packet via StructuralSynthesizer"| CleanA["Splices ClassB_v2 into ClassA_v2 module,\nruns preview + Grouped Notch Transaction"]

    CaseB --> DraftB["Drafting: Isolated in Rifts + Separate ResearchLanes anchored at spell_A0"]
    DraftB --> PromoteB{"Intent in MelderOps?"}
    PromoteB -->|"Cooperative feature work"| LeaseB["Prevent upfront via MelderOps Actor Lease\non (app.orders, ClassA) — sequential handoff"]
    PromoteB -->|"Competitive A/B exploration"| TournamentB["ResearchSet.join flags Divergent Join:\nWinner supersedes (force=True) or Synthesizer reconciles via part_diff"]
```

### 2.1 Case A — Agent 1 Changes `ClassA` and Agent 2 Changes `ClassB` in `app/orders.py` (Module False Sharing)
- **During Rift Drafting:** Complete isolation via Tier 3 `ScopedSysModules`.
- **Naive Promotion Trap:** If Agent 1 promotes `orders_v2` (`ClassA_v2`, `ClassB_v1`) and Agent 2 promotes `orders_v3` (`ClassA_v1`, `ClassB_v2`) by replacing the whole module, Agent 2 wipes out `ClassA_v2` in module custody and on disk—leaving a split-brain if `SpellIndex(ClassA)` still points to `ClassA_v2` in RAM.
- **How Melder's Existing AST Machinery Solves It (Plus 1 Investigation Gap):**
  - [`PartDiffStrategy`](../src/melder/mutation_research/diff/strategies/part_diff_strategy.py) and [`StructuralSynthesizer`](../src/melder/mutation_research/synthesis/structural_synthesizer.py) (`MutationResearch.synthesize_candidate`) already split modules into top-level `(name, "class" | "function")` spans (decorators included) and splice `take_classes=["ClassB"]` from Agent 2's donor module into Agent 1's promoted base module!
  - **Investigation Observation (`<module_body>` Import Gap):** `PartDiffStrategy._part_texts` tracks top-level imports and constants as a synthetic `("<module_body>", "module")` residue, **whereas `StructuralSynthesizer.synthesize` currently splices only `take_functions` and `take_classes`**. If Agent 2 also added `import decimal` at the top of `app/orders.py` to support `ClassB_v2`, splicing `ClassB_v2` alone drops `import decimal` unless additive `<module_body>` imports are merged or flagged back to the agent.
  - **Live Instance Note:** Re-executing the synthesized `app.orders` creates a new Python `type` object for `ClassA_v2` (though its `SpellCodeDigest` `spell_id` remains identical unless `ClassA` directly embeds `ClassB`), so grouped promotion should refresh both `app.orders` and its resident spells together.

### 2.2 Case B — Agent 1 and Agent 2 Both Change `ClassA` in `app/orders.py` (True Class Conflict)
- **No Intra-Class Method Auto-Merge (By Design):** [`PartDiffStrategy`](../src/melder/mutation_research/diff/strategies/part_diff_strategy.py) treats the **class** as the atomic part (*"methods ride their class's text — the class IS the part"*). Blindly splicing methods from two agents inside one class risks breaking `__init__` / `__slots__` / `self._state` invariants.
- **Divergence Detection Already Built:** When Agent 1 promotes `spell_A1` first and Agent 2 attempts to join its lane (still anchored at `spell_A0`), [`ResearchSet._join_locked`](../src/melder/mutation_research/research_set/research_set.py) raises `RuntimeError: Divergent join`, requiring either an explicit winner (`force=True`) or a reconciling synthesis using `part_diff` + `stage_ancestry([spell_A1, spell_A2])`.

---

## 3. Recommended `MelderOps` Actor Coordination Rules (Simple v1 -> Scalable v2)

| Progression Stage | Rule in `MelderOps` Actor Layer | Complexity Required in Melder |
| :--- | :--- | :--- |
| **Stage 1 (Fastest Path to Running Actors)** | **1 Actor leases 1 Module at a time** (sequential handoff via actor messages). | **Zero merge logic needed.** Single-owner module evolution + Grouped Notch Promotion handles 100% of workflows cleanly. |
| **Stage 2 (Parallel Same-Module Feature Work)** | Actors lease `(module_name, part_name)` in the graph and submit **part-scoped packets** (`touched_parts=["ClassB"]`, `base_module_sha`) to a **single Module-Commit Actor** per module. | Commit Actor uses `StructuralSynthesizer` when `<module_body>` is clean (or additive-imports-only), and bounces `part_diff` back to the second actor if `<module_body>` collided. |
| **Stage 3 (Competitive A/B Exploration)** | Two actors intentionally explore competing implementations of `ClassA` in separate Rifts + `ResearchLane`s. | Already supported: Judge actor tests both Rifts and promotes the winner (`force=True`) or delegates reconciliation via `part_diff`. |

---

## 4. Open Questions to Validate During Spike

1. **Unbound Repo Classes During Repo Scan:** When scanning an existing repo that does *not* yet have `@scan_bind` decorators everywhere, should repo scan bind **every** discovered user module as a `SyntheticModule` spell automatically (giving immediate `module_view` / `parts_view` / `impact_view` + Conduit module injection over the whole repo) while binding individual classes as Spells only when explicitly decorated or requested?
2. **Additive Import Synthesis:** Should [`StructuralSynthesizer.synthesize`](../src/melder/mutation_research/synthesis/structural_synthesizer.py) gain an opt-in `merge_imports: bool = False` (or report `<module_body>` drift in its return dict) so callers immediately know when a donor part relies on newly added module-level imports?
