# Investigation 06: Grouped Notch / Promotion Transactions (`PROMOTE_GROUP` / `Conduit.notch_spells`) & All 4 `TransactionMediator` / `Spellbook` Design Forks

- **Parent Epic:** [`00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md`](./00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md)
- **Verification Step:** Step 5 (Audit `TransactionMediator`, `NotchTransactionStrategy`, & `Spellbook._notch_spell` / `_apply_notch` -> RAISE All 4 Forks to Mark)
- **Target Package Homes:** `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/strategies/` + `Spellbook` + `Conduit`
- **Status:** Core Transaction Architecture Spike — Verify Against Codebase & RAISE to Mark

---

## 1. Why Single-Spell `notch_spell` Breaks Real Multi-Object Evolution

Today, [`Conduit.notch_spell`](../../src/melder/aether/conduit/conduit.py) (`line 5836`), [`Spellbook._notch_spell`](../../src/melder/aether/spellbook/spellbook.py) (`lines 4176–4820`), and [`NotchTransactionStrategy`](../../src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/strategies/notch_transaction_strategy.py) (`lines 52–57`) switch **one `SpellIndex` (`binding_key`) per transaction** and immediately run structural compiler validation (Phases 1–4) before reopening conduit gates.

In real development (whether human Python, CLI, Style 3 bytecode delta hot-patch, or `Nexus` Rift callers), single-spell notching hits **four hard walls**:

1. **Co-Dependent Signature Deadlock (Chicken-and-Egg Refusal):**
   - Suppose `StripeGateway@v2` changes `charge(amount: int)` -> `charge(amount: int, currency: str)` (`IGatewayV2`), and `CheckoutService@v2` updates its constructor/contract to require `IGatewayV2`.
   - Notching `StripeGateway@v2` first **fails validation** because active `CheckoutService@v1` still demands `IGatewayV1`!
   - Notching `CheckoutService@v2` first **fails validation** because active `StripeGateway@v1` does not satisfy `IGatewayV2`!
2. **Module <-> Resident Spell Split-Brain:**
   - Once modules are first-class `SyntheticModule` spells ([`05`](./05_INVESTIGATION_first_class_synthetic_module_spells_and_module_crystal.md)), promoting `CheckoutService@v2` must atomically notch `SpellIndex("payments.checkout")` -> `checkout_mod_v2` (and swap Tier 2 `ScopedSysModules["payments_prod"]["payments.checkout"]`) inside the **exact same gate window** so DI `meld()` and Python `import payments.checkout` never observe mismatched versions.
3. **Repeated Runtime Quiescence & Torn Intermediate Reads on `3.14t`:**
   - Notching 5 related spells sequentially parks and drains `ConduitLineageGateOps` **5 separate times**, exposes 4 intermediate half-upgraded states to live free-threaded `meld()` traffic in between calls, and leaves the Frame half-mutated if step 4 fails!
4. **Dropped Audit Metadata at the Promotion Boundary:**
   - `Conduit.notch_spell` (`conduit.py:5836-5843`) only takes `(spell_index, spell, spell_id, change_reason)`—passing **no `actor`, `reason`, or `metadata` kwargs** into `Spellbook._record_research_promotion` (`spellbook.py:4318-4321`), leaving `TransitionEntry` metadata empty!

---

## 2. What Already Exists in `ChangeControlManager` & `Spellbook` (80% Already Built!)

Direct inspection of `src/melder/aether/aetheric_frame/dev_ops/change_control_manager/` and `spellbook.py` revealed that **no new transaction engine is needed**:

1. **[`TransactionMediator`](../../src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py) (`lines 55–111`, `786–1261`) & [`ChangeControlOrchestrator`](../../src/melder/aether/aetheric_frame/dev_ops/change_control_manager/orchestrator/orchestrator.py) (`lines 376–450`):**
   - Already acquire multi-scope `EXCLUSIVE` claims atomically via `embargo_manager.try_acquire` over **sorted scope keys** (so two concurrent Rifts calling `promote_group` on overlapping keys never deadlock—one waits cleanly on a scope-local condition!).
2. **[`NotchTransactionStrategy`](../../src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/strategies/notch_transaction_strategy.py) (`lines 193–312`):**
   - **Already** computes plural `conduit_ids` (expanding to linked borrowers/providers and ward lineage roots), plural `scope_claims`, plural `binding_keys`, and plural `quiesce_root_conduit_ids`—parking all affected `ConduitLineageGateOps` in `on_start`, draining active `meld()` calls to zero, and reopening all gates in `on_end` on every exit path!
3. **[`TransactionSession`](../../src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_session.py) (`lines 162–165`):**
   - Already implements `open -> committing -> committed` / `open -> abort_only -> aborted`, runs `_commit_validators` before `_commit_hooks`, and unwinds `_rollback_actions` in **reverse registration order** on abort.
4. **[`Spellbook._check_notched_version`](../../src/melder/aether/spellbook/spellbook.py) (`line 4731`) & `#330` Late-Bind Batch Window Precedent (`lines 7197–7223`):**
   ```python
   self._run_post_conjure_structural_phases([spell])
   ```
   - Not only does `_run_post_conjure_structural_phases` **already accept a `list` of spells**, look at `Spellbook.bind`'s contract (`spellbook.py:7197-7223`, `#330`, `2026-11-23`): late `bind()` *already* reuses an outer bind-family transaction window, runs `Phases 1-4` once at the **outermost window commit** on all spells bound inside that window, and **undoes every spell in the window before propagating an error** if compilation refuses! `PROMOTE_GROUP` (`notch_spells`) brings that exact `#330` batch-window pattern to notching.

---

## 3. Proposed `PromoteGroupTransactionStrategy` (`PROMOTE_GROUP` / `Conduit.notch_spells`)

```mermaid
sequenceDiagram
    participant Caller as Caller / Rift / Delta Loader
    participant Med as Frame TransactionMediator
    participant Gates as ConduitLineageGateOps
    participant Book as Spellbook & ScopedSysModules
    participant Comp as _run_post_conjure_structural_phases
    participant Rec as Crystallizer / Nexus / MutationResearch

    Caller->>Med: notch_spells([models_v2, gw_v2, checkout_mod_v2, checkout_svc_v2], expected_from_ids, actor, reason, metadata)
    Med->>Med: Atomic try_acquire EXCLUSIVE on sorted union of spellbooks, conduits & binding_keys
    Med->>Gates: on_start -> park & drain union of affected conduit lineages ONCE
    Med->>Book: Check optimistic preconditions (selected_spell_id == expected_from_spell_id)
    loop Ordered Flip (1. Module Spells + Tier 2 ScopedSysModules -> 2. Providers -> 3. Borrowers)
        Med->>Book: Push reverse rollback closure + flip in-memory SpellIndex & LookupContainer pointers
    end
    Med->>Comp: Run structural phases (1-4) ONCE across combined batch [gw_v2, checkout_svc_v2, ...]
    alt All Compiler Phases & Contracts Pass
        Med->>Book: Mark downstream borrower spells dirty for next meld()
        Med->>Rec: Emit ModuleCrystals, SpellIndexCrystals, Nexus swaps & Grouped TransitionEntry ONCE
        Med->>Gates: on_end -> reopen conduit gates
        Med-->>Caller: Committed Receipt (promoted, group_id, dirtied_dependents)
    else Any Precondition or Compiler Phase Fails
        Comp-->>Med: Poison session (abort_only)
        Med->>Book: Unwind _rollback_actions in reverse order (zero SQLite/Nexus churn!)
        Med->>Gates: on_end -> reopen conduit gates (zero broken microsecond ever exposed)
        Med-->>Caller: Refused / Aborted Receipt + exact compiler diagnostics
    end
```

---

## 4. The Four Critical Design Forks Discovered in `TransactionMediator` & `Spellbook`

> [!IMPORTANT]
> Reading `transaction_mediator.py` (`lines 786–1261`), `notch_transaction_strategy.py` (`lines 193–312`), and `spellbook.py` (`lines 4176–4820`) surfaced **four concrete architectural forks** that the investigating agent MUST verify and **RAISE to Mark in Step 5**:

### Fork 1 — `TransactionMediator` Thread Affinity & Gate Parking vs. External Caller / Actor Lifetimes
- **Hard kernel facts:**
  1. [`TransactionMediator.end_transaction_by_request_id`](../../src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/transaction_mediator.py) (`lines 868–871`) strictly enforces **`session.owner_thread_id == threading.get_ident()`** (thread-local stack).
  2. [`NotchTransactionStrategy.on_start`](../../src/melder/aether/aetheric_frame/dev_ops/change_control_manager/transaction_manager/strategies/notch_transaction_strategy.py) (`lines 279–312`) **parks all affected `Conduit` creation gates** until `on_end`.
- **Consequence:** A caller (especially an async/multi-threaded actor system or slow external test runner) must **never** open a `TransactionMediator` session while drafting code, running `pytest`, or awaiting an LLM/network call—doing so freezes live `meld()` traffic and raises a thread-ownership error if ended from another worker thread!
- **Proposed Law (Verify & Confirm with Mark):** Keep `PROMOTE_GROUP` strictly a **synchronous, single-call, `<1ms` commit verb (`Conduit.notch_spells(...)`)**:
  - *Draft & Stage Phase (Lock-free, seconds/minutes, any thread):* Build `SyntheticModule`s in Tier 3 `ScopedSysModules`, run tests, and call `bind_inactive` to park candidate spells on their `SpellIndex`es (zero gates parked, zero mediator session open).
  - *Commit Phase (`<1ms`, single synchronous thread):* `conduit.notch_spells(...)` opens `TransactionMediator`, parks gates, flips pointers, validates, emits, and closes on that exact thread before returning!

### Fork 2 — Deferring `Crystallizer.emit` & `Nexus` Swaps Inside `Spellbook._apply_notch` (`lines 4461–4500`)
- **Hard kernel fact today:** In [`Spellbook._apply_notch`](../../src/melder/aether/spellbook/spellbook.py) (`lines 4461–4500`), single-spell notch currently emits `SpellIndexCrystal` to `Crystallizer` (which may write/journal) and swaps `Nexus` spell records **before** `_check_notched_version` (`line 4731`) runs—and if `_check_notched_version` refuses, `_revert_refused_notch` has to emit compensating backward updates!
- **Design Fork for `PROMOTE_GROUP`:** For a batch of `N` spells (`N = 5` or `10`), emitting `N` crystals and `N` Nexus updates *before* batch validation—only to revert all `N` when spell `#5` has a type mismatch—causes `2N` wasted persistence/projection churn and pollutes history with half-applied steps.
- **Proposed Change (Verify in `spellbook.py:4350-4820` & Raise to Mark):** Flip all `N` in-memory `SpellIndex` + `LookupContainer` + `ScopedSysModules` pointers first -> run `_run_post_conjure_structural_phases(uncompiled_batch)` -> **only after validation passes**, emit `Crystallizer` crystals, swap `Nexus` records once, and record the grouped `MutationResearch` `TransitionEntry`!

### Fork 3 — How Callers Test `bind_inactive` `v2` Spells in a Rift *Before* `PROMOTE_GROUP` (Protecting `Spell.__slots__` Hot `meld()` Fast-Door!)
- **Hard kernel facts:**
  1. [`Spellbook._refuse_taken_address`](../../src/melder/aether/spellbook/spellbook.py) (`lines 4640–4642`) enforces: *"There is one active spell per address per frame."*
  2. While `CheckoutService@v2` is staged via `bind_inactive`, calling `conduit.meld("CheckoutService")` on `"payments_prod"` resolves **`v1`, NOT `v2`**!
  3. Meanwhile, [`Spell.__slots__`](../../src/melder/aether/spellbook/spell.py) (`lines 314–315`) explicitly protects the C-slot layout of the ultra-hot `meld()` fast-door!
- **Three Options to Verify & Present to Mark:**
  - **Option A (Zero `meld()` hot-path impact — Simplest):** Inside the Rift, `mod_v2` is live in Tier 3 `ScopedSysModules`. Callers instantiate and unit-test their Python classes directly (`mod_v2.CheckoutService(FakeGateway())`), use `preview_candidate`, and let `notch_spells` enforce DI compiler validation (Phases 1–4) atomically at commit.
  - **Option B (Zero `meld()` hot-path impact — Full End-to-End DI Rehearsal):** Spin up a lightweight ephemeral rehearsal `AethericFrame` (cloning/grafting the Formation slice via `GraftRunner` / `RestoreEngine` with `v2` active in that scratch Frame) whenever full `Conduit.meld()` + disposal-hook testing is desired before promoting to `"payments_prod"`.
  - **Option C (Rift-Scoped `ContextVar` Overlay on `SpellIndex` + `Creations`):** Teach `SpellIndex` + `Creations` to check the Rift `ContextVar` so `conduit.meld("CheckoutService")` inside `rift_a` resolves `rift_a`'s staged `v2` spell into a Rift-local `Creations` table. Ergonomic, **but** adds a `ContextVar` check or branch near `meld()`—must benchmark on `3.14t` before ever touching the fast-door!

### Fork 4 — *"Structure Is the Contract"* vs. Already-Built Upstream Singletons & Top-Level `from X import Y` Bindings
- **Sub-question 4A (Upstream cached `Existence.unique` singletons):**
  - Look at `Spellbook._apply_notch` (`lines 4381–4382`): *"Mark only: each rechecks and rebuilds at its next meld; objects already built keep what they were built with."*
  - Under Guardrail 2 (*"Structure Is the Contract"*), if `HttpServer@v1` (`Existence.unique`) was already melded and holds `self._checkout = CheckoutService@v1`, Melder **never** secretly mutates or destroys that live `HttpServer@v1` instance. Verify and confirm with Mark how `notch_spells`'s returned receipt (`dirtied_dependents: ["HttpServer"]`) lets a caller that *wants* `HttpServer` rebuilt on `v2` explicitly call `conduit.purge(...)` / re-meld `HttpServer` cleanly!
- **Sub-question 4B (Python top-level `from payments.models import ChargeRequest` import bindings):**
  - If `payments.checkout` executed `from payments.models import ChargeRequest` at import time (`v1`), `checkout_v1.__dict__["ChargeRequest"]` holds a direct pointer to `ChargeRequest@v1`. If a caller promotes **only** `payments.models@v2` without re-executing/promoting `payments.checkout`, `checkout_v1` still points at `ChargeRequest@v1`!
  - Verify whether `PROMOTE_GROUP` should inspect `ModuleCrystal.ast_from_import_targets` and either (a) include/re-hydrate dependent synthetic modules automatically on request, or (b) list `stale_from_import_modules: ["payments.checkout"]` in the promotion receipt (or refuse if strict)!

---

## 5. Step 5 Agent Verification & Escalation Checklist (RAISE to Mark)

1. Read `transaction_mediator.py`, `notch_transaction_strategy.py`, `transaction_request.py`, `conduit.py:5835-5950`, and `spellbook.py:4175-4820` line-by-line to confirm every claim in Sections 2–4.
2. Check whether `ChangeControlTransactionRequest.spellbook_id` (currently a single `Optional[str]`) should widen to `spellbook_ids: Tuple[str, ...]` so `PROMOTE_GROUP` can atomically notch across two linked `Spellbook`s in the same `AethericFrame` (`NotchTransactionStrategy._seal_scope_keys` already takes `Set[str]`!).
3. **STOP & RAISE Step 5 to Mark:** Walk Mark through **Forks 1, 2, 3, and 4** + cross-Spellbook support and record his owner rulings before moving to Step 6.
