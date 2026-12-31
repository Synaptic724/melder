# Investigation 07: Same-Module Multi-Caller Concurrency, `StructuralSynthesizer` `<module_body>` Imports, and All 4 Class/`Protocol`/Module Name Collision Mechanisms

- **Parent Epic:** [`00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md`](./00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md)
- **Verification Step:** Step 6 (Audit `PartDiffStrategy`, `StructuralSynthesizer`, `ResearchSet._join_locked`, & `SpellInputUtils.normalize_frame_key` -> RAISE to Mark)
- **Status:** Proposed Investigation & Architecture Analysis — Verify Against Codebase & RAISE to Mark

---

## Part 1: What Happens When 2 Callers Change Classes in the Same Module?

 Python imports (`sys.modules`), custody (`SyntheticModule` / `ModuleCrystal`), and `.py` files on disk are **MODULE-grain** (`payments/checkout.py`), whereas DI resolution (`Spell` / `SpellIndex`) and `SpellCodeDigest` (`spell_id`) are **CLASS/FUNCTION-grain** (`CheckoutService`, `RefundService`).

Because of that grain boundary, *"2 callers/agents in separate Rifts editing classes inside `payments/checkout.py`"* splits into **two completely different runtime scenarios**:

```mermaid
flowchart TD
    Start["Caller 1 (Rift 1) & Caller 2 (Rift 2) Both Touch payments/checkout.py"] --> Kind{"Same Class or Disjoint Classes?"}
    Kind -->|"Case A: Caller 1 edits CheckoutService,\nCaller 2 edits RefundService"| A["Module-Grain False Sharing"]
    Kind -->|"Case B: Both Caller 1 & Caller 2\nedit CheckoutService"| B["True Class-Grain Semantic Conflict"]

    A --> A1["While Drafting: 100% Isolated in Tier 3 Rift ScopedSysModules"]
    A1 --> A2{"At Promotion Time"}
    A2 -->|"Naive whole-module replace"| Bug["Split-Brain & Lost Update!\nCaller 2 wipes CheckoutService@v2 from ModuleCrystal & disk\nwhile SpellIndex(CheckoutService) still points to v2 in RAM"]
    A2 -->|"Part-scoped synthesis via StructuralSynthesizer"| Clean["Splices RefundService@v2 into checkout_v2 -> checkout_v3\n(Requires <module_body> import check!) -> PROMOTE_GROUP"]

    B --> B1["While Drafting: Isolated in Rifts + Separate ResearchLanes from spell_0"]
    B1 --> B2["Caller 1 promotes spell_1 -> Caller 2 hits ResearchSet._join_locked:\nRaises RuntimeError: Divergent join"]
    B2 --> B3["External Coordinator (actor system / Human) Chooses:\n1. Winner supersedes (force=True), OR\n2. Reconcile via part_diff + stage_ancestry([spell_1, spell_2]) -> spell_3"]
```

### 1.1 Case A — Disjoint Classes in One Module (`CheckoutService` vs. `RefundService`) & The `<module_body>` Import Gap
1. **What Melder *already* ships to solve Case A:**
   - [`PartDiffStrategy`](../../src/melder/mutation_research/diff/strategies/part_diff_strategy.py) (`lines 258–301`) and [`StructuralSynthesizer`](../../src/melder/mutation_research/synthesis/structural_synthesizer.py) (`lines 123–240`, exposed via [`MutationResearch.synthesize_candidate`](../../src/melder/mutation_research/mutation_research.py) `lines 2985–3108`) already parse top-level `(name, "class" | "function")` spans (with decorators attached!) and splice `take_classes=["RefundService"]` from Caller 2's donor module into Caller 1's promoted base module (`checkout_v2`) in descending line order!
2. **Investigation Finding #1 (`<module_body>` Import Gap in `StructuralSynthesizer`):**
   - Look at `PartDiffStrategy._part_texts` (`part_diff_strategy.py:295-301`): top-level imports and module constants are tracked as a synthetic `("<module_body>", "module")` residue.
   - Look at `StructuralSynthesizer.synthesize` (`structural_synthesizer.py:128-130`): it splices **only** `take_functions` and `take_classes`!
   - **Concrete failure:** If Caller 2 added `from decimal import ROUND_HALF_UP` at line 3 of `payments/checkout.py` so `RefundService@v2` could round refunds, splicing `take_classes=["RefundService"]` into `checkout_v2` **drops `from decimal import ROUND_HALF_UP`**, causing `NameError` at runtime!
   - **Proposed fix to investigate:** Have `StructuralSynthesizer` detect `<module_body>` AST import/constant deltas between donor and base, always report `donor_module_body_delta` in its output dict, and optionally offer `merge_additive_imports: bool = False` for non-conflicting top-level imports.
3. **Investigation Finding #2 (Class Object Re-Execution Identity):**
   - Executing synthesized `checkout_v3` creates a new Python `type` object for `CheckoutService@v2`. Its `SpellCodeDigest` `spell_id` stays **identical** (unless `CheckoutService` directly embeds `RefundService`), so `PROMOTE_GROUP` should refresh `SpellIndex("payments.checkout")` -> `checkout_v3` smoothly while respecting *"Structure Is the Contract"* for already-built `CheckoutService@v2` instances.

### 1.2 Case B — Both Callers Edit the Same Class (`CheckoutService`)
1. **Why Intra-Class Method Auto-Splicing Must NEVER Be Added:**
   - `PartDiffStrategy` (`line 28`) explicitly states: *"methods ride their class's text — the class IS the part."* Auto-merging Caller 1's edited `__init__` / `charge()` with Caller 2's edited `refund()` silently corrupts `self._state` and `__slots__` invariants.
2. **Divergence Detection Is Already Built:**
   - When Caller 1 promotes `spell_1` first and Caller 2 attempts to join its lane (still anchored at `spell_0`), [`ResearchSet._join_locked`](../../src/melder/mutation_research/research_set/research_set.py) (`lines 2244–2257`) raises `RuntimeError: Divergent join`, giving external coordinators (actor systems or human developers) two explicit, clean paths:
     - **Path 1 (Competitive A/B Tournament):** Evaluator promotes the winning candidate with `force=True`.
     - **Path 2 (Cooperative Reconciliation):** Reconciler reads `MutationResearch.part_diff(left=spell_1, right=spell_2, part_name="CheckoutService")` (`mutation_research.py:2621-2738`), authors `CheckoutService@v3`, calls `stage_ancestry([spell_1, spell_2])` (minting a multi-parent `ResearchNode`), and promotes via `PROMOTE_GROUP`.

*(Note on Guardrail 1 — Keeping Git Out of Melder: Cooperative task leasing—such as Stage 1 "1 actor leases 1 module", Stage 2 "1 commit actor per module serializes part-scoped packets", or Stage 3 "competitive A/B lanes"—lives 100% outside Melder, in the external actor layer!)*

---

## Part 2: All 4 Class, `Protocol`, and Module Name Collision Mechanisms Uncovered in `melder 0.2.8316`

Mark specifically flagged hitting class-name collisions in Melder. Inspecting `general_helpers.py`, `lookup_container.py`, `spell_code_digest.py`, and `synthetic_module.py`—and running Empirical Probe 3 ([`12_EMPIRICAL_PROBE_SUITE`](./12_EMPIRICAL_PROBE_SUITE_python_314t_findings_and_repro_harness.md))—uncovered **four distinct collision mechanisms**:

### Collision #1 — Same Short Class Name Across Different Modules (`payments.stripe.Client` vs. `payments.webhooks.Client`)
- **Exact source trace:** [`SpellInputUtils.normalize_frame_key`](../../src/melder/utilities/helpers/general_helpers.py) (`lines 257–290`) normalizes any class target to **`cls.__name__.lower()`**—discarding `cls.__module__` and `cls.__qualname__`!
- **Measured failure (`Probe 3`):**
  ```python
  book.bind(spell=billing_mod.Client, existence="unique")
  book.bind(spell=shipping_mod.Client, existence="unique")
  # Raises RuntimeError: Binding signature already active in this frame: frame_key='client', binding_name='__default__'
  ```
  Both classes claim `("client", "__default__")` in [`LookupContainer`](../../src/melder/aether/aetheric_frame/lookup_container.py) (`lines 115–127`) across the entire `AethericFrame`!

### Collision #2 — Same `Protocol` Short Name Across Different Modules (Even When Used as `spellframe=` With Different Impl Classes!)
- **Measured failure (`Probe 3`):** Suppose `billing_mod` defines `class Repo(Protocol)` + `class ImplA`, and `shipping_mod` defines `class Repo(Protocol)` + `class ImplB`:
  1. Binding both protocols (`resolvable=False`) raises `RuntimeError` on `frame_key='repo', binding_name='__default__'`.
  2. **Even worse:** Binding `book.bind(spell=billing_mod.ImplA, spellframe=billing_mod.Repo, binding_name="impl")` followed by `book.bind(spell=shipping_mod.ImplB, spellframe=shipping_mod.Repo, binding_name="impl")` **STILL COLLIDES** (`frame_key='repo', binding_name='impl'`) because `normalize_frame_key(shipping_mod.Repo)` reduces `shipping_mod.Repo` to `'repo'`, erasing the fact that `billing_mod.Repo` and `shipping_mod.Repo` are two completely unrelated `Protocol` types!

### Collision #3 — One Class Bound Under Two Roles/Configurations (`Spell ID collision detected`)
- **Exact source trace:** Because [`SpellCodeDigest`](../../src/melder/aether/spellbook/bind/spell_code_digest.py) (`lines 202–228`) defines `spell_id` strictly as the SHA-256 of *what the target is* (its code, never how it was bound), calling:
  ```python
  book.bind(spell=HttpClient, binding_name="internal", existence="unique")
  book.bind(spell=HttpClient, binding_name="external", existence="unique")
  ```
  raises `RuntimeError: Spell ID collision detected`! (Today callers must define distinct factory functions or thin role subclasses `class ExternalHttpClient(HttpClient): pass`.)

### Collision #4 — Multi-Version `SyntheticModule` Collision on Evolution & `RestoreEngine` Replay
- **Exact source trace:** Evolving `OrderProcessor` in place inside `orders_mod` and calling `book.bind` collides on `LookupContainer` unless routed through copy-on-write `orders_mod_v2` + `bind_inactive` + `notch_spells`. And on checkpoint replay, when `SpellIndex` holds both parked `v1` and active `v2` from different revisions of `"payments.checkout"`, `RestoreEngine` needs version-keyed `ModuleCrystal` hydration ([`05`](./05_INVESTIGATION_first_class_synthetic_module_spells_and_module_crystal.md)) rather than a single global `_registered_modules_by_name["payments.checkout"]` slot!

---

## Step 6 Agent Verification & Escalation Checklist (RAISE to Mark)

1. Read `src/melder/utilities/helpers/general_helpers.py` (`SpellInputUtils.normalize_frame_key`), `src/melder/aether/aetheric_frame/lookup_container.py`, and `src/melder/aether/conduit/meld/` to trace every consumer of `frame_key`.
2. Evaluate the cleanest, backward-compatible design options for **Collisions #1 & #2**:
   - **Option A (Qualified Identity + Unambiguous Short-Name Alias):** Key `LookupContainer` canonically by `<module>.<qualname>` (or `<qualname>` when opted in), while allowing `conduit.meld("Client")` short-name lookup to succeed whenever `"client"` maps to a *unique* `SpellIndex` in the Frame (and raising a teach-grade `AmbiguousShortNameError` naming `billing_mod.Client` and `shipping_mod.Client` only when 2+ modules define `Client`!).
   - **Option B (Explicit `namespace=` parameter on `bind()` / `Spellbook`):** Keep bare `cls.__name__.lower()` default unless `namespace="billing"` or `qualify_by_module=True` is configured on `SpellbookConfiguration`.
3. Read `src/melder/mutation_research/synthesis/structural_synthesizer.py` (`lines 120–360`) and verify the exact AST behavior for `<module_body>` imports during `synthesize_candidate`.
4. **STOP & RAISE Step 6 to Mark:**
   - Present all 4 collision mechanisms (#1–#4) and ask Mark which collision cases were the ones biting him and whether he prefers **Option A** or **Option B** for `normalize_frame_key`!
   - Ask Mark whether `StructuralSynthesizer` should report `<module_body>` import deltas only, or also offer `merge_additive_imports=True`.
