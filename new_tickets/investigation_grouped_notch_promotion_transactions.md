# Investigation: First-Class Grouped Notch / Promotion Transactions via Frame `TransactionMediator`

- **Type:** Investigation / Architecture Spike
- **Status:** Proposed
- **Target Runtime:** Python 3.14+ free-threading (`3.14t`) · Melder (`ChangeControlManager` / `TransactionMediator` / `Spellbook` / `Nexus`)
- **Companion Investigations:**
  - [`investigation_first_class_module_spells_and_module_crystal.md`](./investigation_first_class_module_spells_and_module_crystal.md)
  - [`investigation_scoped_sys_modules.md`](./investigation_scoped_sys_modules.md)

> [!IMPORTANT]
> **Why This Matters for Agent Simplicity in Nexus:** When an agent updates a class, its containing module (`SyntheticModule`)—and often a collaborating service or contract—changes at the same time. Extending the Frame's existing [`TransactionMediator`](../src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py) and [`NotchTransactionStrategy`](../src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/strategies/notch_transaction_strategy.py) from a single `binding_key` notch to an **ordered, all-or-nothing Grouped Notch / Promotion Transaction** gives Nexus agents one atomic "commit & see what happens next" verb without building a second Git.

---

## 1. Why Single-Spell Notching Creates Friction in Nexus

Today, [`NotchTransactionStrategy`](../src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/strategies/notch_transaction_strategy.py) repoints **one** `SpellIndex` (`binding_key`) per transaction and runs SpellCompiler structural validation (phases 1–4) at commit before reopening conduit gates. In multi-object agent work through a Nexus `Rift`, single-index notching hits three walls:

1. **Co-Dependent Validation Deadlock (Chicken-and-Egg):**
   Suppose `OrderService` v2 adds a required constructor parameter provided by `OrderValidator` v2.
   - Notching `OrderService` v2 alone fails commit-side validation because `OrderValidator` v1 is still selected.
   - Notching `OrderValidator` v2 alone fails (or breaks callers) because `OrderService` v1 expects `OrderValidator` v1's contract.
2. **Class <-> Parent Module Lockstep (`Spell` + `SyntheticModule`):**
   Once modules are first-class versioned units (see [`investigation_first_class_module_spells_and_module_crystal.md`](./investigation_first_class_module_spells_and_module_crystal.md)), promoting `OrderService` v2 should atomically notch its parent `SyntheticModule("app.orders")` to `mod_v2` (and update Tier 2 `ScopedSysModules`) in the **same** transaction so DI resolution and `import app.orders` never observe a split-brain state.
3. **Torn Failure States & Repeated Runtime Freezes:**
   Notching 4 related spells sequentially drains and reopens `ConduitLineageGateOps` 4 separate times, exposes intermediate half-upgraded states to live `meld()` traffic between steps, and forces the agent in Nexus to hand-roll partial rollback if step 3 fails.

---

## 2. Existing Kernel Seams That Already Do 80% of the Work

A major finding from inspecting `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/` is that **no new transaction engine is needed**—the Frame already owns every primitive required:

- **[`TransactionMediator`](../src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py) & [`ChangeControlOrchestrator`](../src/melder/aether/aetheric_frame/dev_ops/change_control_manager/orchestrator/orchestrator.py):**
  Already acquire multi-scope claims atomically via `embargo_manager.try_acquire` over sorted scope keys (deadlock-free across concurrent threads/Rifts, with scope-local condition waiting on contention).
- **[`NotchTransactionStrategy`](../src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/strategies/notch_transaction_strategy.py):**
  Already computes plural `conduit_ids` (expanding to linked borrowers/providers and ward lineage roots), plural `scope_claims`, plural `binding_keys`, and plural `quiesce_root_conduit_ids`—freezing all affected conduit gates in `on_start` and reopening them in `on_end` on every exit path (commit, abort, or drain timeout).
- **[`TransactionSession`](../src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_session.py):**
  Already implements `open -> committing -> committed` / `open -> abort_only -> aborted`, runs `_commit_validators` before `_commit_hooks`, and unwinds `_rollback_actions` in **reverse registration order** on abort.

---

## 3. Proposed Design: Ordered Grouped Notch Transaction (`NOTCH_GROUP` / `PROMOTE`)

```mermaid
sequenceDiagram
    participant Agent as Nexus Rift Agent
    participant Mediator as Frame TransactionMediator
    participant Gates as ConduitLineageGateOps
    participant Books as Spellbook / ScopedSysModules
    participant Compiler as Commit Validator & SpellSystemStates

    Agent->>Mediator: promote_group([mod_v2, validator_v2, service_v2], expected_base_ids)
    Mediator->>Mediator: Atomic try_acquire EXCLUSIVE on sorted union of spellbooks, conduits & binding_keys
    Mediator->>Gates: on_start -> quiesce & drain union of affected conduit lineages ONCE
    Mediator->>Mediator: Verify optimistic preconditions (current selected_spell_id == expected_base_id)
    loop Ordered Notch Plan (Modules -> Dependencies -> Dependents)
        Mediator->>Books: Register reverse rollback + repoint SpellIndex & Tier 2 ScopedSysModules
    end
    Mediator->>Compiler: Run structural validation (Phases 1-4) ONCE on combined post-state
    alt All Validators Pass
        Compiler-->>Mediator: Valid -> mark downstream dependents dirty + emit GroupedResearchNode
        Mediator->>Gates: on_end -> reopen conduit lineages
        Mediator-->>Agent: Committed Receipt (promoted_ids, group_id, dirtied_dependents)
    else Any Precondition or Validator Fails
        Compiler-->>Mediator: Poison session (abort_only)
        Mediator->>Books: Execute reverse _rollback_actions (restore all SpellIndexes & Tier 2 modules)
        Mediator->>Gates: on_end -> reopen conduit lineages (zero broken state ever exposed)
        Mediator-->>Agent: Aborted Receipt (untouched world + exact validation/conflict diagnostics)
    end
```

### Key Mechanics of the Grouped Transaction
1. **Automatic Module + Child Spell Pairing & Topological Ordering:**
   - When an agent stages updates to classes inside `orders_v2`, the promotion builder automatically includes the parent module's `SpellIndex` alongside the changed class `SpellIndex`es, ordered topologically: **1. Modules (`SyntheticModule`) -> 2. Contracts / Leaf Providers -> 3. Dependent Spells**.
2. **Optional Expected-Base Check (Optimistic Concurrency Guard):**
   - Each notch entry can optionally carry `expected_from_spell_id` (the active `spell_id` when the Rift began drafting). Inside the sealed window, before any pointer flips, if another Rift already advanced one of those indexes, the transaction aborts cleanly with a structured staleness report instead of silently overwriting.
3. **Whole-Packet Validation Before Gate Reopen:**
   - Every `SpellIndex` in the group flips inside the quiesced gate window *before* the commit validator runs phases 1–4 across `staged.binding_keys`, eliminating false chicken-and-egg rejections on co-evolving spells.
4. **"What Happens Next" Receipt for Nexus Agents:**
   - On commit, the transaction returns a single structured payload to the Rift:
     - `committed: True`
     - `promoted`: ordered `(binding_key, from_spell_id, to_spell_id)` transitions
     - `composition_group_id`: optional `GroupedResearchNode` minted in `MutationResearch`
     - `dirtied_dependents` / `outbound_blast_radius`: downstream spells marked dirty in `SpellSystemStates` so the agent (or `MelderOps` coordinator) immediately sees what needs attention next.

---

## 4. Open Questions to Validate During Spike

1. **Cross-Spellbook Packets within One Frame:** `NotchTransactionStrategy._seal_scope_keys` already takes `spellbook_ids: Set[str]`, whereas `ChangeControlTransactionRequest.spellbook_id` is currently a single optional string. Should grouped promotions initially scope to one `Spellbook` (covering 99% of Frame topologies) or widen `spellbook_ids` to a tuple across multiple Spellbooks in the same Frame?
2. **Rift Overlay Cleanup on Commit:** When a Rift promotes its staged packet into Tier 2 (`Frame`), should the committed entries in the Rift's Tier 3 `ScopedSysModules` overlay automatically clear (falling through cleanly to the newly promoted Tier 2 modules) so the Rift can keep working seamlessly on follow-up tasks?
