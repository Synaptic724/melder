# The Book validation flag's paths - melder 0.2.8334 (HEAD a99eb1d40)

Story: https://github.com/Synaptic724/melder/issues/372 (epic https://github.com/Synaptic724/melder/issues/371).

Provenance. Produced on 2026-12-15 by a read-only subagent of melder_0 (reduced onboarding: the special_instructions
files and the synaptic_python_developer Active skills), from source reads; nothing was run. melder_0 re-read the
source behind: B5(a) (also probed: probe_c16_bind_window_mark.py), B5(b) (conduit_resolution_state.py:548-616),
B5(c) (conduit_resolution_state.py:271-325 and 428-483, risk_manager.py:464-496), C2 (spellbook.py:1844-1921 makes
no RiskManager call), C4 (risk_manager.py:358-398, 501-548), C5's stale mapping (spell_system_states.py:491 and
1368-1369), C6 (spellbook.py:6051-6128), C8 (risk_manager.py:550-567 and the publishers' swallowed errors), C9's
first item (spellbook.py:6530-6554), V2 (spellbook.py:4686-4704), R1 (spellbook.py:8135-8153), R4 (risk_manager.py:
358-398) and reader D2 (conduit_meld.py:594-598). Everything else is the subagent's reading, not yet re-verified by
melder_0. "Found by reading, not probed" marks claims no run has tested.

The flag is `Spellbook._spellbook_validation_required`. File abbreviations (under `src/melder/aether/` unless noted):
`sb` spellbook/spellbook.py; `rm` aetheric_frame/dev_ops/risk_manager/risk_manager.py; `sss`
.../spell_system_states/spell_system_states.py; `ss` .../spell_system_state.py; `crs` .../conduit_resolution_state.py;
`meld` conduit/meld/meld.py; `cm` conduit/meld/conduit_meld.py; `ssm` conduit/meld/spellspace_meld.py; `sp`
conduit/spell_space/spell_space.py; `cd` conduit/conduit.py; `cw` conduit/conduit_ward/conduit_ward.py; `tr`
conduit/conduit_ward/transfer/transfer_of_ownership.py; `scs` spellbook/spellbook_creation_system.py; `ccm`
aetheric_frame/dev_ops/change_control_manager/change_control_manager.py; `tm`
.../change_control_manager/transaction_manager/transaction_manager.py; `p3`/`p4`/`p6`
spellbook/spell_compiler/phases/compiler_phase_3/4/6.py; `svs`
spellbook/spell_compiler/system/spell_system_validation_system.py; `snap`
spellbook/spell_compiler/structural_snapshot/structural_snapshot.py; `spell` spellbook/spell.py; `scan`
spellbook/bind/scan.py; `im` aetheric_frame/dev_ops/incident_manager/incident_manager.py.

## Section A: every path that sets, raises, lowers or reads the flag

"Holders" are every conduit whose RiskManager bucket registered the lineage: the Book's root conduit plus the root
conduits of borrowing Books. "The pin" is `_pending_late_bind_spell_ids`.

| # | Trigger | Effect on the flag | Call chain | Evidence |
|---|---|---|---|---|
| R1 | `RiskManager.register_conduit`, from conjure (`SpellbookCreationSystem._activate_conjured_conduit`) and `Conduit.upgrade_to_normal` (`_conjure_existing_conduit`) | First computed value: drops from the initial True, or stays True | `unregister_conduit`, new bucket, `_register_spell_risk` per active owned and borrowed spell, one `_refresh_spellbook_flag` | rm:261-295, 501-548, 550-567; sb:8135-8153; scs:211-301, 1010-1079; sb:9217-9443; cd:2545-2692 |
| R2 | `unregister_conduit`, from R1 and Book teardown (`_cleanup_components`) | None (no refresh; the flag is deleted at sb:948) | Pops the bucket and the reverse map | rm:297-330; sb:8155-8173, 434-459, 929-948 |
| R3 | `register_spell` via `_register_spell_with_risk_manager`: bind after conjure, `_apply_notch`, `_add_contracted_spell`, `_reactivate_contracted_spell`, transfer flip (target) and rollback (source) | Raise or lower; recomputes the lineage from live state, refreshes if tracked | `_register_spell_risk`: adds the lineage, drops `spell:<selected id>`, reads structural validity and the spell-level resolution verdict, then refresh | rm:332-356, 501-548, 601-645; sb:8175-8193, 7548-7552, 4648-4652, 3593-3594, 2015-2016; tr:1706-1707, 1141-1142 |
| R4 | `unregister_spell` via `_unregister_spell_with_risk_manager`: `_cleanup_and_remove_spell`, `_remove_contracted_spell` (active copy), `_clear_contracted_spells_for_conduit`, `_destroy_detached_link_contract`, `_revert_refused_activation`, transfer flip (source) and rollback (target) | Can lower; the lineage keys leave, `spell:<id>` keys stay, a cleaned Spell is a no-op | Discard from `lineages`, both risk sets and the reverse map, refresh | rm:358-398, 569-581; sb:8195-8213, 899-900, 3876-3877, 3950-3952, 4150-4152, 5089-5091 |
| R5 | `refresh_spellbook_flag`, only from `_end_bind_window` (after conjure) | Can lower (the pin was just cleared) | `check_cleaned`, `_refresh_spellbook_flag` | rm:400-433; sb:6308-6367 |
| R6 | `on_structural_validity_change`, from `SpellSystemState.set_validity` (changed values only), `clear_dirty` (if not already valid), `_republish_validity`, `SpellSystemStates.unregister_index` (CLEANED) | Non-valid raises, valid lowers, in every holder | `_update_structural_risk`, refresh, per holder | rm:435-462, 648-669; ss:383-451, 507-547, 743-796; sss:1407-1415 |
| R7 | `on_resolution_validity_change`, from `ConduitResolutionState.set_spell_validity`, `bulk_set_spell_validity`, `set_root_validity`, `bulk_set_root_validity` (changed entries only) | Raise or lower one key; spell-level and root-level verdicts for one id land on the same lineage key; an id with no state gets `spell:<id>` | `_resolve_lineage_id_from_spell_id`, `_update_resolution_risk`, refresh; does not check the conduit tracks the lineage | rm:464-496, 582-599, 671-696; crs:271-325, 327-385, 428-483, 485-543 |
| R8 | `_refresh_spellbook_flag` (end of R1, R3-R7) | Writes `required` = some risky key outside `non_resolvable_index_ids`; the setter ORs in the pin | Sets snapshotted under the RiskManager lock; the setter runs outside every lock; a setter error is swallowed | rm:698-786; sb:8105-8133 |
| S1 | `SpellSystemStates.register_index`: bind, the notch seam, `_revert_refused_activation`, transfer `_mark_lineage_disabled` (untracked case), transfer flip and rollback | Raises holders (gated); a `non_resolvable` flip republishes validity | `_forget_resolution_verdicts_locked` (no RiskManager call), capability flag, late-bind mark, `mark_structural_change` | sss:345-534, 536-592; ss:647-679; sb:7475-7481, 4634-4639, 5085-5088; tr:950-953, 1701-1705, 1159 |
| S2 | Phase 3 on every structural run; `_revert_refused_notch`; snapshot hydrate | Raises (gated, normally transient) | `update_dependencies`, `mark_dependency_change` | p3:1700-1709; sss:910-967; sb:5011; snap:707 |
| S3 | Phase 4 result | Lowers (valid) or raises (invalid when broken, gated when a provider is missing) | `set_validity` / `clear_dirty` | p4:109-177 |
| S4 | Structural snapshot hydrate (conjure, full cache hit) | As S3, but no bucket exists yet | `hydrate_full_hit` | snap:652-730 |
| S5 | `Spell.invalidate_spell`, from `_apply_notch` and `_dispose_spell` (active version) | Raises holders | `mark_structural_change` | spell:1877-1943; sss:972-1011; sb:4672, 5860-5861 |
| S6 | Dependent marks: `compute_impact_closure` (unregister_index, transfer impacts), `mark_dependents_for_revalidation` (`_apply_notch`), `mark_contract_dependents_dirty` (Book contract mutators, the dirty marker), `mark_collection_dependents_dirty` | Raises the holders of every marked dependent, in any Book | `mark_transitively_dirty`, contract mark, `mark_dependency_change` | sss:1013-1189, 1783-1945; sb:6654-6735, 1918-1921, 2009-2011, 3586-3591, 3872-3874, 3946-3948; ccm:829-876 |
| S7 | The meld gate or catch-up finds a spell broken | Raises (invalid pinned) | `_ensure_lineage_resolvable` / `_refresh_dependency_structure`, `set_validity(invalid)` | meld:1034-1046, 1778-1791 |
| S8 | Transfer | Raises (disabled, then gated); a rollback restores the captured old validity | `_mark_lineage_disabled`, `_restore_disabled_validity`, `_lift_disable`, `_mark_lineage_dirty`, `_gate_transfer_impacts` | tr:773-836, 935-1005, 1541-1583 |
| S9 | `unregister_index` | Raises remaining holders (CLEANED) and the closure's dependents | Callback after the registry pop | sss:1300-1417 |
| S10 | `ChangeControlManager.notify_spell_changed` / `notify_provider_changed` | Would raise; no caller in src (grep) | `mark_dependency_change` | ccm:1496-1570 |
| V1 | The meld gate after a structural rerun | Raises (gated at root or spell level) | `_force_resolution_revalidation` (no-op without a resolution state) | meld:1051-1053, 1801-1850 |
| V2 | The notch seam | Raises (the promoted id gated at both levels, root conduit) | `_apply_notch` | sb:4686-4704 |
| V3 | Phase 6 (conjure, `validate_resolution`, the meld's 5-11 passes) | Lowers (valid) or raises (invalid) for every node and root in scope | `run_frame_wide` / `run_local`, `SpellSystemValidationSystem.validate`, `_record_conduit_resolution_state`, bulk setters | p6:330-392, 394-511; svs:105-267; sss:1609-1692 |
| V4 | Visibility failures | Raises (invalid for the whole scope) | Phase 6 local gap; `record_local_resolution_visibility_failure` | p6:463-491; scs:1815-1830, 2605-2665 |
| V5 | Verdict retirement | None: no RiskManager call, the key keeps its last value | `forget_spell` via `_forget_resolution_verdicts_locked` (register_index, unregister_index); `drop_conduit_resolution_state`; the conduit dirty flag only | crs:548-616, 742-787; sss:1446-1562, 1739-1781; cd:1199-1204, 2684; tr:832-836 |
| O1 | Book construction | Sets True | `Spellbook.__init__` | sb:383-384 |
| O2 | Anything before conjure | None (no bucket; the wrappers are gated on `_conjured`) | - | rm:724-727; sb:7469-7481, 7548 |
| O3 | conjure | First value: False only if every key is clean | Phases 4 and 6 before the bucket exists, then R1 | scs:211-301, 517-545, 1010-1079 |
| O4 | Bind after conjure (also scan, an ensure_bound miss, `Conduit.bind`) | Raises: direct True plus the pin, then R3 (structural gated, resolution unknown) | `bind`, pin, `register_index(late_bind_thread_id)`, map publish, `register_spell`, stage | sb:7216-7603; scan:859-899; sb:7780-7813; cd:3701-3710 |
| O5 | That window's commit and end | Commit's dirty marker raises consumers (S6); compile events land while pinned; at the end marks and pin clear and R5 runs; the flag stays True while the new lineage's verdict is unknown, unless melded in the window | `end_transaction`, `_finish_bind_window`, `_compile_committed_late_binds`, `_end_bind_window` | sb:6051-6122, 6284-6463, 6556-6652; ccm:600-624, 829-876 |
| O6 | bind_inactive | None | No `register_index` or RiskManager call; borrowers get a parked copy | sb:6839-7145, 5170-5287; sss:1345-1361; cd:4351-4374; cw:2473-2522, 2555-2591 |
| O7 | ensure_bound hit | None | Returns before any window | sb:7775-7779 |
| O8 | `notch_spell` (either `validate`) | Raises: the resolution key gated; a passing check lowers only the structural key | `_notch_spell`, `_apply_notch` (S1, S6, R3, S5, V2), `_check_notched_version` (S2, S3), fan-out (O9) | cd:6066-6298; sb:4306-4705, 4855-4894 |
| O9 | Notch fan-out to borrowers | Borrower Books raise (copy registered with an unknown verdict; consumer marks); a parked copy stays registered | `_deactivate_borrowed_spell` (no RiskManager call), `_activate_borrowed_spell`, `_reactivate_contracted_spell` (R3), `_emit_index_notch`, `_ensure_contracted_active` (R3) | cd:6906-6980; cw:2351-2417; sb:1844-2107 |
| O10 | Aborted notch | Raises (seam runs back); can lower when an untracked index leaves | `_revert_refused_notch` / `_revert_refused_activation`; `_undo_borrower_fan_out` | sb:4930-5092; cd:6876-6904 |
| O11 | add_to_spell_index / remove_from_spell_index | None found (parked members, untracked minted indexes, parked borrower copies) | `_apply_add_to_index` / `_apply_remove_from_index`, ward member emissions | cd:6520-6729; sb:5170-5287, 5433-5562, 3821-3846; cw:2419-2625 |
| O12 | cleanup_spell of an active version | Raises (S5, S6), then can lower (R4, owner and borrowers) | `Conduit.cleanup_spell`, `_dispose_spell`, ward disposal, `invalidate_spell`, `_cleanup_and_remove_spell`, `_destroy_spell_index`, `unregister_index` (S9) | cd:6731-6874; sb:5564-5907, 764-922, 5289-5397; cw:2524-2553, 2627-2682 |
| O13 | cleanup_spell of a parked version | None, unless the emptied index was tracked (S9) | Parked branch of `_dispose_spell` | sb:5864-5902 |
| O14 | Grant of an active spell, index-link member, dependency link (borrower side) | Borrower raises | `_add_spell_to_contract` / `_contract_member_spell`, `_add_contracted_spell`, marks, R3 | cw:2021-2030, 2473-2522; sb:3513-3594 |
| O15 | Grant of a parked spell | None | `_add_inactive_contracted_spell` | cw:2029-2030; sb:3596-3638 |
| O16 | Removal of an active borrowed copy | Can lower (consumers raised) | `_remove_contracted_spell` | sb:3751-3877; cw:2524-2553 |
| O17 | Contract clear or link sever | Can lower | `_remove_contract`, `_detach_link_contract`, `_destroy_detached_link_contract` (R4); `_clear_contracted_spells_for_conduit` | cw:1140-1225; sb:3880-4152 |
| O18 | bind / link commit | Raises consumers through the default dirty marker over staged keys; for notch UNKNOWN | `_dispatch_commit_hook`, `_default_dirty_marker` | ccm:600-624, 829-876; sb:6556-6652 |
| O19 | Transfer succeeds | Source can lower (R4); target raises (R3); holders raise (S8, S9, S1); dependents raise | `execute`, `_mark_lineage_disabled`, `_flip_registry_and_spellbooks`, contracts, dependencies, `_gate_transfer_impacts` | tr:381-541, 1585-1722, 2161-2314 |
| O20 | Transfer fails | Target can lower; source raises; lineage left gated; an incident is recorded | `_rollback`, `_rollback_spellbook_move`, `_lift_disable(gated)`, `_record_incident` | tr:472-487, 1081-1159, 2490-2585 |
| O21 | A meld while the flag is True (the gate) | Reads; raises (V1, S7, S2); lowers (S3, V3 for its scope) | `_ensure_lineage_resolvable`, `_refuse_open_late_bind`, `_refresh_stale_dependencies`, structural rerun, `_force_resolution_revalidation`, `_ensure_resolution_resolvable`, target pass | meld:970-1062, 1260-1395, 1470-1530, 1734-1850; scs:1760-1830 |
| O22 | The meld's deferred lane (`resolution_required`, any flag value) | Can lower through the 5-11 target pass; whether 8-11 writes verdicts is UNKNOWN | `_ensure_runtime_resolution_ready` | meld:1080-1160 |
| O23 | `Conduit.validate_resolution` | Lowers (fresh verdicts for the root conduit's pool) or raises on errors; respects the pin, ignores marks | `_run_structural_phases`, `_run_resolution_phases_for_conduit`, Phase 6 frame-wide | cd:7238-7305; sb:9562-9583, 9673-9700; scs:1545-1591, 1664-1719 |
| O24 | Root teardown / Book cleanup | The flag is deleted, no refresh; other Books raise (S9) or lower (R4 via sever) | `_cleanup_normal_conduit`, ward cleanup, `drop_conduit_resolution_state`, `Spellbook.cleanup`, R2, `_cleanup_spells`, `unregister_index` | cd:1150-1219; sb:399-489, 600-660, 929-959 |
| D1 | Six warm fast-door guards | Read | See B4 | cm:456-471, 509-516; ssm:401-415, 453-460; cd:5333-5346; sp:696-709 |
| D2 | Two gate entries | Read | See B4 | cm:594-598; ssm:529-533 |

## Section B

B4. The readers. All eight are lock-free live reads; a meld that read False goes on ungated even if the flag rises
a moment later. `meld_existing_spell` (cm:751-912) never reads the flag.
1. cm:456-471, `ConduitMeld.meld`'s warm id door: True misses the guard and takes the full lane; False (no hooks, same
   door epoch and context) serves straight from the captured context's executor - no gate, and
   `resolution_required` is not read (the door epoch covers it).
2. cm:509-516: the same, for a non-empty dict override.
3. cm:594-598, the full lane: True runs `_ensure_lineage_resolvable` (refuses a spell another thread is
   late-binding, catches up stale dependencies, checks change-control dirty roots, reruns structural phases on
   unknown or gated, fails hard on invalid, disabled or CLEANED, reruns resolution on unknown or gated); False runs
   none of it, and only the `resolution_required` lane still runs.
4-6. ssm:401-415, 453-460, 529-533: identical, for `SpellSpaceMeld.meld`.
7. cd:5333-5346, `Conduit.meld`'s warm lane (automatic conduits): True misses and forwards to the door; False serves
   the door's entry without entering it.
8. sp:696-709, `SpellSpace.meld`'s warm lane: the same.

B5. Every way the flag goes from True to False. Every such write is `_set_spellbook_validation_required` called from
`_refresh_spellbook_flag` with an empty pin (rm:698-736, sb:8133):
- L1 conjure or upgrade (R1): reads the live spell-level verdicts that conjure just computed.
- L2 a structural valid event (Phase 4, hydrate): clears that lineage's structural key. Transfer's
  `_restore_disabled_validity` can republish an old captured valid, re-gated right after by `execute`.
- L3 a resolution valid event (Phase 6 scope): clears the lineage key, whichever level published it.
- L4 `unregister_spell`: no verdict involved; right for a lineage that left.
- L5 the `non_resolvable` exclusion: no verdict, by design.
- L6 the pin released at a bind window's end (R5).
- L7 any refresh from an unrelated event while the sets happen to be clean.

It can drop while something is still unresolved:
- (a) Probed (C16): late-bind marks are no RiskManager input and the pin is one list per Book. Another thread's
  bind window, admitted after the first window's session ended (sb:6099-6121), clears the shared list at its start
  (sb:6002-6008, 6242-6251) and its end (6301-6306); the first window's `_end_bind_window` then finds no ids
  (6343-6353), its mark is never cleared and its pin is gone. The probe ends with the flag False after
  `validate_resolution()` while the mark remains; a later late bind raises the flag and the refusals return.
- (b) Verdict retirement never notifies the RiskManager (crs:577-583, by design): when a conduit is not registered
  again after `register_index` forgets its verdict, its key keeps its old clean value (example: a borrower conduit
  when the transfer flip keeps the same selected id, tr:1701-1707). Found by reading, not probed.
- (c) Spell-level and root-level verdicts share one key (crs:320-325 and 478-483 both reach R7): a valid at spell
  level clears a key whose root-level verdict is still gated, and the meld reads the root-level verdict for a
  Phase-5 root (meld:1852-1875). Found by reading; whether a real sequence reaches it is not probed.
- (d) Dropped events: the publishers swallow callback errors (ss:448-451, 544-547, 793-796; crs:322-325, 384-385,
  480-483, 542-543).
- (e) Write races with the GIL off: the refresh's write is unlocked (rm:719-722), and the late bind's direct write
  (sb:7473) races the setter's read-then-store (sb:8133); the bind's own refresh (sb:7548-7552) corrects it after
  the maps are published (sb:7489-7493). Found by reading.

`validate_resolution` writes fresh resolution verdicts for the root conduit's pool and structural verdicts for the
owned spells, never touches marks or the pin, and may not rerun borrowed lineages' structure (UNKNOWN).

B6. Neighbouring signals:
- N1 the pin: one list per Book, shared by every thread (sb:288-294, 6230-6306, 8133).
- N2 late-bind marks (sss:712-829): enforced only by `_refuse_open_late_bind` (meld:1575-1630), reached from the
  gate, the deferred lane and the catch-up walks - in practice only when the flag is True or the spell is
  `resolution_required`; removed only by `_end_bind_window` (ids still in the shared list) or `unregister_index`.
- N3 the `non_resolvable` exclusion (sss:536-592, 677-710; rm:738-772).
- N4 ConduitResolutionState dirty flag and diagnostics (crs:621-787): no RiskManager link; `is_dirty` has no reader
  in src (grep).
- N5 `_dirty_indexes`: `consume_dirty_indexes` (sss:1191-1208) has no caller in src (grep).
- N6 change-control dirty roots: read by the gate (meld:1284-1306, ccm:1646-1676), filled only by
  `notify_spell_changed`, which has no caller in src; the lane is dormant.
- N7 per-spell `resolution_required` / `resolution_complete` and `_door_epoch`: independent of the flag.
- N8 the RiskManager borrows the frame's `DevopsInformationRegistry` and never writes to it (rm:182-259).
- IncidentManager: no flag path writes to it; its only writer is `TransferOfOwnership._record_incident`
  (tr:2490-2585), on `execute`'s failure branch.
- The audit seam: `ChangeControlManager.set_audit_logger` (ccm:399-427) reaches `TransactionManager._audit_log_fn`,
  called once per admitted request (tm:165-187, 461-483); nothing installs one. It sees admissions only, and the
  operations that take no transaction never reach it: the meld gate, `validate_resolution`, `cleanup_spell`
  (cd:6793-6795), the post-commit late-bind compile and window end (sb:6099-6121), and teardown.

## Section C: UNKNOWNs and surprises

- C1 (probed): the C16 root cause, B5(a). By reading: a window starting between the first one's session end
  (sb:6102-6106) and its compile snapshot (6443-6449) leaves the first one's spell uncompiled by its own call.
- C2: parked borrowed copies stay registered: `_deactivate_contracted_spell` makes no RiskManager call
  (sb:1844-1921), so a lender's notch to a broken version (kept active since C15) can hold a borrower Book's flag
  True while the borrower holds only a parked copy. Not probed.
- C3: one unresolved spell turns the whole Book's warm path off: a broken spell left bound (#362, C15) keeps an
  invalid key (p4:157-162), and a registered spell never melded keeps an unknown key, until it is fixed, notched
  back, disposed, melded or `validate_resolution` runs (cost measured on #342: about five times a warm meld).
- C4: `spell:<id>` keys are never removed by `unregister_spell` (rm:389-391) and never excluded (rm:742-748); whether
  any src path writes a verdict for an id with no registered state is UNKNOWN.
- C5: `register_index` maps every id an index ever selected (sss:491) but `unregister_index` pops only the current
  one (sss:1368-1369); an old id points at a cleaned state, whose `spell_index_id` read (ss:214-228) is said to raise
  inside R7 and be swallowed by the publisher (crs:322-325). The raise is the subagent's reading; not probed.
- C6: `Spellbook.end_transaction` runs `_finish_bind_window` only when a transaction type is passed (sb:6093-6122);
  every src caller passes one (grep); a public call without one would leave the pin and the marks behind.
- C7: UNKNOWN whether ward cleanup always removes borrowers' copies before `_cleanup_spells` publishes CLEANED
  (sb:648), and whether every active spell gets a verdict at conjure (rm:620-645 seeds from spell-level verdicts).
- C8: silent misses: `_iter_spellbook_spells` swallows errors (rm:559-566); `_get_risk_manager` returns None on any
  error, so every wrapper silently does nothing (sb:8099-8102); RiskManager docstrings promise RuntimeError after
  cleanup but only `refresh_spellbook_flag` calls `check_cleaned` (rm:430).
- C9: docstring drift: `_stage_spell_for_structural_phases` (sb:6538-6545) still says a notch refuses a failed
  version and the commit validator runs for a notch (both stopped at 0.2.8334); the incident
  `ownership_transfer_needs_revalidation` says "Ownership transfer completed" but is emitted only on failure
  (tr:2569-2585); the RiskManager docstring's "unregister_index FORCEs validation gating" misses that the owner's own
  conduit is unregistered first (sb:899-919).
- C10: unused in src (grep): `notify_spell_changed` / `notify_provider_changed`, the public
  `forget_spell_resolution_verdicts`, the scalar `set_conduit_spell_validity` / `set_conduit_root_validity`,
  `consume_dirty_indexes`, `ConduitResolutionState.is_dirty`; nothing installs an audit logger.
- C11: UNKNOWN: whether the 8-11 deferred pass writes verdicts; the scope of `_register_structural_phases`; the notch
  strategy's staged keys for the commit dirty marker. (Mediator sessions are keyed per thread:
  transaction_mediator.py:551-609, read by melder_0.)
