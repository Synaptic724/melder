# component_patch: DevOps Control Plane (reasons, the gate and the settled announcement; the change-record queue)

## Metadata
- Patch ID: incidents_and_change_records_2026_12_15
- Component: DevOps Control Plane
  - `RiskManager`: src/melder/aether/aetheric_frame/dev_ops/risk_manager/risk_manager.py
  - the verdict publishers `SpellSystemState` and `ConduitResolutionState`, and the registry `SpellSystemStates`:
    src/melder/aether/aetheric_frame/dev_ops/spell_system_states/
  - `ChangeControlManager`: src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_control_manager.py,
    and a new value type `ChangeRecord` in
    src/melder/aether/aetheric_frame/dev_ops/change_control_manager/change_record/change_record.py (no `__init__.py`:
    `transaction_request/` and `orchestrator/` have none)
- Created: 2026-12-15, written before the code; code read at melder 0.2.8334 (codex_features2)
- Revised: 2026-12-15, to architecture_patch.md as rewritten at 20:30Z and melder_0's fixed cross-file API (the
  settled listener, `lineage_has_open_reason`, `dependents_of`, `owner_spellbook_id`; `refresh_spellbook_flag`
  removed; the `spell:<id>` hygiene decided).
- Version: part of the one change at 0.2.8335 (architecture_patch.md, Metadata)
- Detail of the reasons, the gate, the settled announcement, the lock rules and the per-site error decisions:
  code_description_patch_reasons_and_gate.md. The change-record writers (the TransactionMediator, `cleanup_spell`):
  component_patch_transaction_admission_plane.md. Phase 6's recorder: component_patch_spell_compiler.md. Other
  patches own the Spellbook side (the plain setter, the window's start and end, the pin and the direct write
  removed) and the incidents side (the listener that DevOpsManager registers).
- Abbreviations: those of code_description_patch_reasons_and_gate.md, plus `ccm` for change_control_manager.py, `tm`
  for .../change_control_manager/transaction_manager/transaction_mediator.py and `txm` for
  .../change_control_manager/transaction_manager/transaction_manager.py.

## Before (0.2.8334, as read)
### RiskManager
- Per conduit a bucket with `lineages`, `risky_structural` and `risky_resolution`, and a lineage-to-conduits map
  (rm:65-90, 174-220). Spell-level and root-level resolution verdicts fold onto one key (rm:464-496), the last
  write wins (the map, B5 c).
- The flag is computed from a copy of the sets and written outside every lock; the setter's errors are swallowed
  (rm:698-736). Two refreshes of one Book can land out of order (rm:719-722).
- No late-bind input: the Book pins its own flag while a window is open (sb:8105-8133) - the C16 defect (the map,
  B5 a). `refresh_spellbook_flag` (rm:400-433) exists for the window end only (sb:6357-6367).
- Swallowed errors: the seeding (rm:558-567), the selected-id read (rm:539-542), the setter (rm:733-736). No logger
  (rm:174-180); only `refresh_spellbook_flag` calls `check_cleaned` (rm:430) although the class docstring promises it
  for every public method (rm:126-127).
- `unregister_spell` drops the lineage keys but never a `spell:<id>` key (rm:385-396); registration drops
  `spell:<selected id>` (rm:539-544).
- Nothing tells anyone when a lineage has nothing left to check.
### SpellSystemState, ConduitResolutionState
- Seven publishers swallow every callback error: ss:448-451, 544-547, 793-796; crs:322-325, 378-385, 480-483,
  536-543. Spell-level and root-level publishers call the same callback (crs:29-42).
### SpellSystemStates
- `register_index` and `unregister_index` retire the selected id's verdicts in every conduit state
  (sss:494-499, 1352-1358, 1389-1396) and notify nobody, by design (crs:577-583; sss:1490-1497): a conduit that is not
  registered again keeps its last clean key (the map, B5 b).
- The downstream walk exists only as a marking walk (`mark_dependents_for_revalidation`, sss:1074-1124, through
  `_mark_dependents_locked`, sss:1126-1189). The owner-Book map `_index_owner_spellbook_id` (sss:200, written at
  sss:501-508, popped at sss:1377-1378) has no public read.
### ChangeControlManager
- Nothing records a change once it has committed or aborted. The audit seam (ccm:399-427) forwards to the
  transaction manager, which sees admissions only; nothing installs it (the map, B6).
- It constructs the TransactionMediator and hands it a bound admission callable (ccm:224-235).

## After
### RiskManager
- Reasons per bucket: structural (as today), spell-level resolution (`risky_resolution`, spell level only),
  root-level resolution (NEW `risky_root_resolution`, from published root-level verdicts only) and late-bind window
  (NEW `open_windows`, keyed by the window's request id). Each bucket also records its Book's `spellbook_id` (the
  public, write-once `Spellbook.id`, sb:2142-2167), and a new map `_conduits_by_spellbook: Dict[str, Set[str]]` finds
  a Book's buckets.
- The gate: any open reason after the `non_resolvable` exclusion (today's rule, rm:738-772), computed and written
  under the RiskManager lock in the same lock hold as the change (architecture_patch.md, scope 1 and invariant 1).
- The settled announcement, to listeners registered with `add_lineage_settled_listener`:
  `(spellbook_id, lineage_id, "validated")` when a change leaves the lineage with no open structural, spell-level or
  root-level reason in any bucket of that Book and it had one before; `(spellbook_id, lineage_id, "removed")` when
  `unregister_spell` leaves no bucket of that Book tracking the lineage (a disposal, a transfer out; CONFLICT 7,
  settled); `(None, lineage_id, "removed")` when its structural validity becomes `CLEANED`. The per-Book test, the
  entry points that run it and its lock holds: the code
  description, "Lineage Settled". Listeners are called with the lock released; an error is logged at ERROR with
  exc_info and the next listener runs (documented best-effort logging; incidents are descriptive, im:48-65).
- `lineage_has_open_reason(spellbook_id, lineage_id)` answers the same per-Book predicate under the lock, for the
  producers to call right after they open an incident and before they name a dependent (architecture_patch.md,
  scope 3).
- A new logger, `_logger: SafeLogger`, resolved in `__init__` through
  `InitHelpers.resolve_channel_logger(self, groups=["dev_ops", "risk"], system_groups=["dev_ops", "aether"],
  channels="system")` - the profile's primary path and the shape the Spellbook uses (sb:2122-2132); torn down last in
  `cleanup` (`self._logger.cleanup()`, then `del self._logger`).
- `register_conduit` creates the bucket before it seeds, as today; a seeding error propagates after the new bucket is
  removed and the Book's flag is written True; a replaced bucket's open windows move to the new one; a replacement
  announces the lineages it settled, comparing the replaced bucket with the seeded one.
- `refresh_spellbook_flag` is removed with its only caller (sb:6357-6367; architecture_patch.md, scope 8).
- Every public method calls `check_cleaned()` first, as the class docstring promises.
- `unregister_spell` also drops `spell:<spell.spell_id>` at both levels (architecture_patch.md, scope 8) -
  `spell_id` stays readable after a Spell's cleanup (src/melder/aether/spellbook/spell.py:488, 699-701).
- Docstrings: the class (risk model, threading, lifecycle, the announcement), `_ConduitRiskState`, and every changed
  method; the lock line "the manager never takes the registry lock" (rm:711-714) becomes "never while holding its
  own lock"; the refresh's "the Book's setter runs outside every lock" (rm:716-722) is replaced.
### SpellSystemState, ConduitResolutionState
- The seven publishers call their callback with no try/except; an error propagates to the publisher's caller. A
  bulk publish stops at the first raising entry. The per-site reasons: the code description, "Edge and Error
  Semantics".
- `set_root_validity` and `bulk_set_root_validity` publish through `on_root_resolution_validity_change`; the
  spell-level publishers keep `on_resolution_validity_change` (crs:29-42 unchanged).
- Docstrings: `_republish_validity`'s "contained exactly as set_validity contains it" (ss:526-528); the four
  setters' Contract lines on forwarding (crs:292-293, 347, 449-451, 505).
### SpellSystemStates
- `_forget_resolution_verdicts_locked(spell_id, *, lineage_id: Optional[str], change_reason)` calls
  `self._risk_manager.on_resolution_verdicts_retired(lineage_id)` once per call, under the registry lock, when a
  RiskManager is attached (explicit optionality: `set_risk_manager` may pass None, sss:1419-1432) and the lineage is
  known - also when no conduit state held a verdict, so every holder returns to "waiting for a check" (settled choice
  4). Callers: `register_index` passes `lineage_id=index_id` (sss:496-499); both branches of `unregister_index` pass
  it (sss:1355-1358, 1392-1396); `forget_spell_resolution_verdicts` passes the lineage its spell-id map names for the
  id (`state.spell_index_id`, under the registry lock), or None for an id it does not know (sss:1518-1525).
- `ConduitResolutionState.forget_spell` still runs no callback (crs:548-616); its docstring names the registry as the
  notifier for the lineage.
- NEW `dependents_of(index_ids: Iterable[str]) -> Set[str]`: the downstream walk of `_mark_dependents_locked` - the
  reverse edges (`direct_dependents`) and the SpellContract consumers by binding key, every Book, each index once
  (sss:1149-1171) - extracted into `_walk_dependents_locked(seeds) -> Tuple[Set[str], Set[str]]`, which both use. It
  marks nothing, excludes the seeds, drops indexes with no registered state (as the marking skips them,
  sss:1175-1177), ignores empty ids, runs under the registry lock and raises RuntimeError after cleanup.
- NEW `owner_spellbook_id(index_id: str) -> Optional[str]`: the owner-Book map's entry under the registry lock; None
  for an empty or unknown id; RuntimeError after cleanup.
- Docstrings: the class's Owned State and Lifecycle (sss:75-108), `register_index` (sss:368-374), `unregister_index`
  (sss:1317-1321), `forget_spell_resolution_verdicts` (sss:1484-1497), `_forget_resolution_verdicts_locked`
  (sss:1533-1555), `mark_dependents_for_revalidation` and `_mark_dependents_locked` (the shared walk).
### ChangeControlManager and ChangeRecord
`ChangeRecord` is a frozen dataclass with value-only fields:

| Field | Type | Meaning |
|---|---|---|
| `change_id` | str | the root request id (`tx-` plus a uuid4 hex, txm:248) or an operation id (`op-` plus a uuid4 hex) |
| `change_type` | str | the transaction's lowercase name (`bind`, `notch`, `conjure`, ...) or `cleanup_spell` |
| `initiator_kind` | Optional[str] | the twin identity's `owner_kind`; None when the change had no identity |
| `initiator_id` | Optional[str] | the twin identity's `owner_id`; None when the change had no identity |
| `spellbook_id` | Optional[str] | the Book the change targeted |
| `conduit_ids` | Tuple[str, ...] | the conduits the change named |
| `spell_id` | Optional[str] | the spell id the change named, when it named one |
| `spell_index_id` | Optional[str] | the index id the change named, when it named one |
| `why` | Optional[str] | the caller's `change_reason` where the verb takes one (the notch); else None |
| `outcome` | str | `committed`, `aborted` or `failed` |
| `recorded_at` | float | `time.time()` when the record was written (the clock of the request's `created_at`, txm:249) |

- Class constants (no module constants): `OUTCOME_COMMITTED`, `OUTCOME_ABORTED`, `OUTCOME_FAILED` and
  `TYPE_CLEANUP_SPELL = "cleanup_spell"` as `ClassVar[str]`. `__post_init__` raises TypeError for a field of the
  wrong type and ValueError for an empty `change_id` or `change_type` or an unknown `outcome`.
- `ChangeControlManager.CHANGE_RECORD_LIMIT: ClassVar[int] = 256` (ccm imports ClassVar, ccm:12; settled choice 2).
- New owned fields, in `__slots__` (ccm:128-149) and initialized in `__init__` before the mediator is constructed
  (ccm:224): `_change_records_lock: threading.Lock` and `_change_records: Deque[ChangeRecord]` =
  `collections.deque(maxlen=CHANGE_RECORD_LIMIT)`. The queue's own lock, not the manager's `_lock`: it is a leaf -
  nothing is called while it is held - so a root end never waits on the manager's other bookkeeping.
- `record_change(record: ChangeRecord) -> None`: `check_cleaned()`; TypeError when `record` is not a
  `ChangeRecord`; appends under the queue lock; the oldest record is dropped by `maxlen`.
- `list_change_records() -> Tuple[ChangeRecord, ...]`: `check_cleaned()`; under the queue lock returns
  `tuple(self._change_records)`, oldest first - a detached tuple of frozen records.
- The mediator is constructed with `record_change_fn=self.record_change`, beside `admit_request_fn=self.admit_request`
  (ccm:224-235).
- `cleanup`: after the child managers - the mediator among them (ccm:300-313) - clears the queue under its lock,
  then `del self._change_records` and `del self._change_records_lock`.
- Meld never reads the queue. Nothing in either writer reads the frame's mode.
- Docstrings: the class (Purpose, Contract, Owned State, Threading, Lifecycle) and the two methods.

## Interface Deltas
- Public (user-facing): none. RiskManager, the registries and ChangeControlManager are internal (rm:168-172,
  sss:138-142, ccm:122-126).
- RiskManager, names fixed by melder_0's cross-file API:
  - `open_window_reason(conduit_id: str, window_id: str) -> None`, `close_window_reason(conduit_id: str,
    window_id: str) -> None`: TypeError for a non-str id, ValueError for an empty one, RuntimeError after cleanup;
    no change for a conduit with no bucket; each writes the Book's flag.
  - `add_lineage_settled_listener(listener: Callable[[Optional[str], str, str], None]) -> None`: TypeError when not
    callable; a listener already registered is not added twice. Replaces the first draft's
    `add_reason_closed_listener`.
  - `lineage_has_open_reason(spellbook_id: str, lineage_id: str) -> bool`, under the lock; TypeError, ValueError and
    RuntimeError as above.
  - `LINEAGE_SETTLED_VALIDATED = "validated"` and `LINEAGE_SETTLED_REMOVED = "removed"`, `ClassVar[str]`.
- RiskManager, names chosen here: `on_root_resolution_validity_change(conduit_id: str, root_id: str, validity:
  Optional[SpellValidity]) -> None`; `on_resolution_verdicts_retired(lineage_id: str) -> None`.
- RiskManager, removed: `refresh_spellbook_flag`.
- SpellSystemStates, fixed names: `dependents_of(index_ids: Iterable[str]) -> Set[str]` and
  `owner_spellbook_id(index_id: str) -> Optional[str]`; internal: `_walk_dependents_locked`, and the keyword
  `lineage_id` on `_forget_resolution_verdicts_locked`.
- ChangeControlManager: `record_change`, `list_change_records`, `CHANGE_RECORD_LIMIT`; new type `ChangeRecord`.
- Required of the Spellbook (its patch): `_set_spellbook_validation_required(required: bool)` is a plain store - no
  lock, no callback, no pin - because it now runs under the RiskManager lock; the window end calls
  `close_window_reason`.

## State and Failure Deltas
- RiskManager state: `_ConduitRiskState` gains `risky_root_resolution`, `open_windows` and `spellbook_id`; the manager
  gains `_conduits_by_spellbook`, `_lineage_settled_listeners: Tuple[Callable[[Optional[str], str, str], None], ...]`
  (replaced whole under the lock, read once per announcement) and `_logger`. `cleanup` clears the buckets and both
  maps as today, deletes the listeners under the lock, deletes the lock, then cleans and deletes the logger.
- Failures that propagate now: a publisher's callback error (seven sites); a seeding error (after the new bucket is
  removed and the flag written True); a failed selected-id read in `_register_spell_risk`; RuntimeError from any
  RiskManager, SpellSystemStates read or ChangeControlManager public method after cleanup.
- Failures logged, not propagated: a listener's error (ERROR, exc_info, through the RiskManager's logger) - the only
  broad `except Exception` this component adds, the announcement's documented best-effort kind that
  architecture_patch.md invariant 9 allows.
- A failed seeding leaves the Book's flag True and the conduit untracked: every meld of that Book runs the gate until
  the conduit is registered again (safe, slow); the Spellbook wrapper logs it (sb:8146-8153).
- ChangeControlManager state: the queue and its lock; at most 256 records per frame, oldest dropped; lost with the
  frame (no persistence, architecture_patch.md non-goals).

## Dependency and Ordering
- One change with the Spellbook's patch: while the Book keeps its pin and its direct write, the RiskManager is not
  the only writer and the gate is not the flag (architecture_patch.md, invariant 1).
- DevOpsManager registers the incidents' listener after both managers exist (dom:158-174; the incidents patch).
  DevOpsManager cleans the IncidentManager before the RiskManager (dom:201-203); a publication in between can only
  come from another thread, because the frame cleans the registry first (af:365-370), and would be logged.
- The producers (Spellbook, meld and conduit patches) use `lineage_has_open_reason`, `dependents_of` and
  `owner_spellbook_id`; they land in the same change.
- The queue exists before the mediator is constructed; the mediator's writer (the transaction admission patch)
  depends on it.
- Order inside the change (architecture_patch.md, Migration 3): reasons, the gate and the announcement with the
  SpellSystemStates reads first.

## Validation Expectations
- Failing first, every run with the GIL off: `.venv_new/Scripts/python.exe -X gil=0 -m pytest <files> -q`; read only
  failures; nothing is run or reported with the GIL on (settled choice 5).
- New, tests/unit/melder/aether/dev_ops/risk_manager/test_risk_manager_reasons.py:
  - a spell-level `valid` leaves an open root-level reason of the same lineage open, and the flag up (fails today);
  - registration and retirement create no root-level reason; a never-root spell's spell-level `valid` lowers the flag;
  - windows: open raises the flag; another id's close leaves it; the own close lowers it; open and close are
    idempotent; an open window survives `register_conduit` of its conduit and leaves with `unregister_conduit`;
    non-str and empty ids raise; a conduit with no bucket changes nothing;
  - serialization with threads: a Book setter that blocks on an event in its first call makes a second write wait,
    and the final flag equals the gate of the final sets;
  - settled: a Book with two buckets is announced only when the last bucket drops the lineage's reasons; a lineage
    open only through `spell:<id>` keys or windows is never announced; `unregister_spell` that leaves no bucket of
    the Book tracking the lineage announces `(B, L, "removed")`, and one that leaves another bucket of the Book
    tracking it runs the `validated` test; a re-registration announces what it settled; `unregister_conduit`
    announces nothing;
    CLEANED announces `(None, L, "removed")` whether or not a bucket tracks L; `lineage_has_open_reason` agrees with
    the announcements;
  - listeners: called with the lock released (a listener that runs `open_window_reason` on another thread joins
    within a timeout); a raising listener is logged at ERROR and the next listener runs; a duplicate add registers
    once; a non-callable raises TypeError;
  - retirement raises the flag of every Book whose conduit tracks the lineage and announces nothing;
  - every public method raises RuntimeError after cleanup; cleanup is idempotent.
- New, tests/unit/melder/aether/dev_ops/spell_system_states/test_spell_system_states_dependents_of.py: edges and
  contract consumers across Books; seeds excluded; indexes with no state excluded; a cycle terminates; nothing marked
  (validity, flags and the dirty set unchanged; no RiskManager callback); empty seeds give an empty set;
  `owner_spellbook_id` answers the recorded owner, None after `unregister_index` and for an unknown or empty id; both
  raise RuntimeError after cleanup; `_mark_dependents_locked`'s existing tests pass unchanged.
- Rewritten to the new contract (they pin today's swallowing, silence or a removed method), under
  tests/unit/melder/aether/dev_ops/: risk_manager/test_risk_manager.py
  `test_iter_spellbook_spells_swallows_lookup_errors` (:552) and
  `test_refresh_spellbook_flag_ignores_missing_spellbook_and_swallow_errors` (:622, retired with the method);
  risk_manager/test_risk_manager_refresh_spellbook_flag.py (:100, :118, :134, :148: retired with the method, their
  cases moved to `close_window_reason`); spell_system_states/test_spell_system_state.py :198 and :275;
  spell_system_states/test_conduit_resolution_state.py :153 and :301;
  spell_system_states/test_spell_system_states_non_resolvable.py :327;
  spell_system_states/test_spell_system_states_verdict_retirement.py :217 (now one retirement call per register and
  unregister). Its `_RecordingRiskManager` double, and any double standing in for the RiskManager, gains
  `on_root_resolution_validity_change` and `on_resolution_verdicts_retired`: a missing method now raises instead of
  being swallowed.
- Kept: spell_system_states/test_conduit_resolution_state_forget_spell.py :134 (`forget_spell` still notifies nobody).
- New, tests/unit/melder/aether/dev_ops/change_control_manager/test_change_control_manager_change_records.py: 257
  records keep the last 256, oldest dropped; a tuple read before an append does not change; a non-record raises
  TypeError; RuntimeError after cleanup; cleanup idempotent; 8 threads appending 100 records each with the GIL off
  raise nothing and leave 256; `ChangeRecord` is frozen and refuses a wrong type, an empty id or an unknown outcome.
- Component (real frame, dynamic): a borrower whose lineage's verdicts are retired by a registration keeps its
  Book's flag up until a check (case b of the map); a Phase-5 root whose root-level verdict is gated keeps the flag
  up after a spell-level `valid` for it (case c); a notched version's direct meld publishes its root-level verdict,
  the Book's flag drops and `validated` is announced for it.
- Suites the diff reaches, once, capped: tests/unit/melder/aether/dev_ops, and the meld, notch, late-bind and
  transfer suites.

## CONFLICT and UNKNOWN
- Settled since the first draft: the stored count and the key wording (scope 1), Phase 6's recorder (scope 8,
  settled choice 10; component_patch_spell_compiler.md), the notch's root-level mark (settled choice 13).
- Remaining, detailed in code_description_patch_reasons_and_gate.md: CONFLICT 4 (residual gap: a notched version
  whose spell-level verdict already reads valid, with no Phase-5 root blueprint and no `resolution_required` flag,
  publishes no root-level verdict at its direct meld; `validate_pending()` runs the target pass whatever the
  verdicts read, so the manual path always clears it); UNKNOWN 2-6, 10 and 11.
- CONFLICT 7, settled by melder_0 (2026-12-15): a lineage leaving every bucket of its Book through `unregister_spell`
  is announced `(B, L, "removed")`, not `validated`.
- UNKNOWN 7: the group tokens of the new logger follow the convention seen (sb:2126-2132) but no dev_ops object logs
  today; the hosted provider's routing for them is not verified.

## Choices made here (confirmed by melder_0, 2026-12-15; told to the owner)
1. A separate root-level callback rather than a `level` argument on the existing one.
2. The registry notifies the RiskManager once per retirement call, also when no conduit held a verdict.
3. The seven publishers propagate (no logger at any of them) rather than gaining loggers.
4. A listener's error is logged by the RiskManager, which gains a logger for it, rather than propagated.
5. `register_conduit` carries open windows over and writes the flag True when seeding fails.
6. Every public RiskManager method calls `check_cleaned()`.
7. `unregister_conduit` (teardown) announces nothing; a re-registration announces by comparing buckets.
8. The settled test counts raw reasons: no `non_resolvable` exclusion, no windows, no `spell:<id>` keys.
9. `dependents_of` drops indexes with no registered state, as the marking walk skips them.
