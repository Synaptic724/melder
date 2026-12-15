# Design notes: the Book validation flag, incidents and change records

- Status: DRAFT. The owner found the design as discussed reasonable (2026-12-15) and expects a lengthy refactor;
  his directions are marked as such, the rest are melder_0's proposals, and section 5 lists what is still open.
- Tickets: https://github.com/Synaptic724/melder/issues/372 (story) under
  https://github.com/Synaptic724/melder/issues/371 (change management epic); C16 of
  https://github.com/Synaptic724/melder/issues/209.
- Code read: melder 0.2.8334 (codex_features2, a99eb1d40). The full trace is `flag_paths_map_0_2_8334.md` beside
  this file; its header says which claims melder_0 re-read in source.
- Next: look further into the change manager with the owner, agree the design, then write the patch documents
  under `system_docs/patches/active/` before any code (the patch framework).

## 1. Why this exists

- C16: a late bind's mark can outlive its window when another thread binds on the same Book during the first
  bind's post-commit check; other threads' melds of the spell are then refused as "being late-bound" until
  `cleanup_spell`, and `validate_resolution()` only hides it until the next late bind (probe:
  `artifacts/correctness_defects_20261017/probes/probe_c16_bind_window_mark.py`).
- The Book's validation flag is one bool fed by several sources, and it can drop while something is still
  unresolved in five ways (section 2.2).
- Nothing records what broke or what changed. An agent meets an error or a slow meld and cannot ask melder why.
- The flag costs about five times a warm meld while it is up (#342, GIL off: 474 ns by id and 780 ns by class with
  it down, 2701 ns and 3219 ns with it up).
- The owner's framing (2026-12-15): melder does not manage agents; it gives them an interface to understand the
  system. A system meant to understand change and mutation has to say which problems occurred and what caused them.

## 2. Findings (as the code is today)

### 2.1 The flag
- `Spellbook._spellbook_validation_required`. Three writers: construction (True, spellbook.py:384), a late bind (True
  plus the Book's pin, spellbook.py:7462-7481), and the RiskManager's push (risk_manager.py:698-736, through
  `_set_spellbook_validation_required`, spellbook.py:8105-8133, which ORs in the pin).
- Eight meld readers. Down: a warm meld is served from its cached build with no checks. Up: the meld runs the gate
  (`_ensure_lineage_resolvable`: late-bind refusal, dependency catch-up, structural rerun, hard failure on broken,
  resolution rerun) (conduit_meld.py:594-598 and the map's B4).
- Raised by: a bind after conjure, a notch (it resets the promoted version's verdict to gated,
  spellbook.py:4686-4704), a transfer, a grant of an active spell, any check that finds a problem. Lowered by:
  fresh valid verdicts (a meld's passes, `validate_resolution()`, conjure) and a lineage leaving.

### 2.2 Ways the flag drops while something is unresolved
- (a) Probed (C16): late-bind marks are no RiskManager input, and the pin is one list per Book shared by every
  thread; a window's last step runs after its claims are released (spellbook.py:6099-6122), and the next window's
  start empties the list (spellbook.py:5993-6008, 6230-6251).
- (b) A retired verdict never reaches the RiskManager, by design (conduit_resolution_state.py:548-616), so a key
  can keep a stale clean value. Read, not probed.
- (c) Spell-level and root-level verdicts for one id share one key, last write wins
  (conduit_resolution_state.py:271-325 and 428-483; risk_manager.py:464-496). Read, not probed.
- (d) The verdict publishers swallow callback errors with `except Exception: pass`, so a failed event is lost
  (conduit_resolution_state.py:320-325, 478-483). Read.
- (e) Unlocked flag writes with the GIL off (risk_manager.py:719-722; spellbook.py:7473 against 8133). Read.

### 2.3 The RiskManager (frame DevOps, owned by DevOpsManager)
- Per conduit: the lineages it tracks, `risky_structural` and `risky_resolution` key sets, and a lineage-to-
  conduits map; any non-valid verdict is risky; lineages bound resolvable=False are excluded; it pushes one bool per
  Book (risk_manager.py:93-180, 698-772). It already keeps named, keyed reasons - this is the "smart counter",
  without the late-bind reason, the owners, or a way to read the keys.
- It holds a reference to the information registry and never writes to it (the trace, B6 N8).

### 2.4 The late-bind window
- The window's ids live in `Spellbook._pending_late_bind_spell_ids` (one list per Book); the marks live in
  `SpellSystemStates.late_bind_thread_ids`, keyed spell id -> thread id (spell_system_states.py:713-797); the meld
  refuses a mark held by another thread (meld.py:1575-1629) and only reads marks while the flag is up.
- Mediator sessions are per thread (transaction_mediator.py:551-609). After conjure a bind claims the root
  conduit's scope EXCLUSIVE (bind_transaction_strategy.py:196-302; embargo_manager.py:876-912), so two bind windows
  on one Book never overlap; they meet only after the first one's claims are released.

### 2.5 The IncidentManager (frame DevOps, owned by DevOpsManager)
- `IncidentManager`: incidents by id (`inc-N`), an RLock, and a borrowed information registry "for future reporting";
  `create_incident(kind, severity, summary, spell_index_id, root_ids, details)`, `get_incident`, `list_incidents`
  filtered by status, index and kind (incident_manager.py:18-268). Internal only: reached through
  `Aether._get_incident_manager(frame)` (aether.py:2896-2904); no agent-facing surface.
- `Incident`: kind (free text; the docstring's example is "validation_failed"), severity (info, warning, error,
  critical), status (open, acknowledged, resolved, suppressed - plain setters, "what resolved means" left to higher
  tooling), summary, index id, root ids, details (incident.py:14-60, 272-319).
- Missing: a Book, a cause, timestamps, deduplication, automatic resolution, a link to what keeps it open.
- Contract: descriptive only, never read by meld, no policy decisions - recording a problem must not change
  behaviour (incident_manager.py:48-65). Only producer: a failed ownership transfer.

### 2.6 The DevopsInformationRegistry (owned by the frame)
- The objects' twins: Books, conduits, wards, clusters and the cloud each attach a `DevopsIdentity` and push their
  own metadata (devops_identity.py:12-133; a Book pushes its id, whether it is conjured and its conduit,
  spellbook.py:4155-4172). It mirrors ownership, links and clusters both ways and the live transactions, and keeps
  a `DevopsFactRecord` per fact family and region (reporter, generation) stamped by each transaction at commit
  under its claims (devops_information_registry.py:41-262, 385-438; transaction_strategy.py:185-236). Five
  information strategies build caller-paid, ids-only reports from it.
- The owner's ruling (2026-12-15): it is for emitted data, not for events like these.

### 2.7 The ChangeControlManager (frame DevOps)
- Owns the transaction manager (in-flight requests), the conflict and embargo managers (claims), the orchestrator
  (commit and abort) and the TransactionMediator; holds pending changes by index id, per-conduit component-of,
  dirty spells and dirty roots, and the commit, abort, structural-validation and dirty-marking hooks
  (change_control_manager.py:62-150).
- Nothing records a change once it has committed or aborted. The audit seam (`set_audit_logger`,
  change_control_manager.py:399-427) is never installed and sees admissions only. The dirty-root lane is dormant
  (`notify_spell_changed` has no caller). `cleanup_spell` is a structural change outside the mediator, and stays
  outside it (the owner's ruling of 2026-12-12, #371).

### 2.8 Side findings from the trace
- `_stage_spell_for_structural_phases`' docstring still describes the notch before C15 (spellbook.py:6530-6554).
- A parked borrowed copy stays registered with the RiskManager, so the borrower's flag follows the lender's lineage
  (spellbook.py:1844-1921).
- `spell:<id>` keys are never removed (risk_manager.py:358-398).
- An untyped `end_transaction` skips a bind window's end (spellbook.py:6051-6128).
- Dormant lanes: `consume_dirty_indexes`, `ConduitResolutionState.is_dirty`, `notify_spell_changed`.

## 3. The owner's directions so far (2026-12-15)

1. Melder does not manage agents; it provides an interface for agents to understand the system.
2. The Book should only flag that a problem occurred; DevOps keeps the record of it.
3. Trace every path that triggers the flag first (done: the map).
4. The DevopsInformationRegistry is for emitted data, not these events.
5. The problems are incidents, the IncidentManager's job.
6. Incidents are pinned to a Book and get resolved; a Book with any active incident keeps its flag up.
7. The change manager keeps a small record of who changed what and why - which object, which Book - as a queue of a
   few hundred, the oldest dropped. Changes and incidents are two separate kinds of event, and an incident traces
   back to the change that caused it.
8. Persistence, or a push to the Crystallizer, comes later.
9. An issue that remains broken is associated with a root cause or a change.
10. Melder itself opens an incident and resolves it.
11. Conjure goes down the incident path in dynamic mode; incidents must not be possible in automatic mode.
12. A dynamic conjure opens one incident per broken spell, and a later meld's check can close it, which makes
    the steps deterministic.
13. A dynamic conjure with broken spells returns its conduit - a broken conduit - and agents look up its incidents.

## 4. Proposed design (melder_0, not decided)

### 4.1 Three jobs, one owner each
- Signal: "should this meld check before trusting its cache" - cheap, read on every meld, allowed to go up and down.
- State: "what is wrong right now, and who opened it" - open reasons, each named and owned.
- Record: "what changed" (change records) and "what broke" (incidents) - read by agents, never by meld.

### 4.2 Responsibilities

| Object | Owns | Does | Must not |
|---|---|---|---|
| Spellbook / Conduit | spells, indexes, the operations | performs operations, pushes its twin, reads the gate | keep a list of problems, decide the flag, keep a record |
| SpellSystemStates | lineage truth: validity, marks, verdicts | changes state, reports each change (never swallowed) | decide the gate, keep history |
| RiskManager | the open reasons per conduit and the gate | opens and closes reasons, keeps the gate, announces closes | validate, keep history, know about incidents |
| ChangeControlManager | change records (a bounded queue) | records each change: who, what, why, outcome | gate, decide on incidents |
| IncidentManager | incidents (problems an agent should act on) | opens, refreshes and resolves incidents, answers queries | gate, be read by meld |
| DevopsInformationRegistry | the twins and relationships | stays as emitted data | hold these events |
| DevOpsManager | the frame's managers | wires them: a reason close resolves its incidents | hold state of its own here |

### 4.3 Reasons (RiskManager)
- Keys: a structural reason per lineage; a resolution reason per (conduit, level, id), so spell and root verdicts no
  longer share a key; a late-bind reason per bind window. Each carries its owner, the change id that opened it.
- Open and close are idempotent by key; a window can only close its own reason. The Book keeps no list and no pin.
- The gate is "open reasons > 0", a counter kept under the RiskManager's lock; it cannot drop while a reason is open.
- Fixes C16 and drop paths (a), (c) and (e); (d) by never swallowing a callback; (b) needs a rule (section 5).

### 4.4 Change records (ChangeControlManager) - after the owner's direction 7
- A small, value-only record: change id (the transaction's request id, or an operation id for a change taken
  outside the mediator such as `cleanup_spell`), type (bind, notch, transfer, ...), initiator (the twin identity:
  Book or conduit), target (index id, spell id, Book, conduit), why (the caller's reason, e.g. `change_reason`,
  which a notch already takes), outcome (committed, aborted, failed), time.
- Written where the change ends: the orchestrator's finalize for transactions, a direct report for `cleanup_spell`.
- A bounded queue of a few hundred, oldest dropped (`collections.deque(maxlen=N)` under its own lock), read cold,
  never by meld.

### 4.5 Incidents (IncidentManager) - after the owner's directions 5, 6, 9, 10 and 11
- Melder owns an incident end to end: it opens it and it resolves it (direction 10). Agents read, acknowledge and
  suppress; they never open or resolve one.
- Dynamic mode only (direction 11): every path that can leave something broken is dynamic-only (section 4.12).
- Each incident names its root cause and the change that surfaced it (direction 9): the root cause is the
  validation verdict itself - its code (SELF_DEPENDENCY, AMBIGUOUS_PROVIDER, HIDDEN_PROVIDER, an unresolved input)
  and the spells and providers it names - and the change is the change id of what made or found it broken (a late
  bind, a notch, a transfer, a dynamic conjure). Example: C15's TimedGreeter - change: the notch; root cause:
  AMBIGUOUS_PROVIDER (two Clocks); resolved by: the cleanup_spell that disposed a Clock, once a check passes.
- Opened at the source that finds the problem, which already raises the error with its cause and remedy: the late
  bind's post-commit compile, the notch's check, the meld gate finding a broken spell, a dynamic conjure
  (section 4.12); and, as today, a failed transfer.
- New fields: the Book it is pinned to (and the affected conduits), the cause (the change id), the reason key that
  keeps it open, opened at, resolved at and resolved by, and a count with a last-seen time.
- Deduplicated per reason: the next meld that finds the same broken spell refreshes the incident, it does not open
  another.
- Resolved when its reason closes (fixed, notched back, disposed): the RiskManager announces the close, and the
  IncidentManager resolves what is pinned to that reason (wired by DevOpsManager).
- The owner's direction 6 holds by construction: an open incident has an open reason, an open reason keeps the
  flag up. The IncidentManager stays non-deciding and meld never reads it; agents acknowledge or suppress (labels).

- How a broken spell recovers (meld.py:1260-1283): a meld does not re-check a lineage already marked `invalid` - it
  fails at once; it re-runs the structural check only for `unknown` or `gated`. So the meld is the check, not the
  fix: a change that touches the cause (a provider bound, an extra provider disposed, the spell notched or rebound)
  marks the broken lineage gated again, the next meld or `validate_resolution()` re-checks it, and a pass closes the
  reason, so melder resolves the incident, recording the fixing change and the check. To verify per kind of fix: that
  it re-gates the broken lineage (#362 measured a provider bound; a disposal re-gates dependents through the impact
  closure, by reading) - a fix that does not would leave the incident open until `validate_resolution()`.

### 4.6 Tracing a problem
- Incident -> its cause (change id) -> the change record (who, what, why, Book) -> and its reason key -> the
  current state. Two separate kinds of record, joined by the change id.

### 4.7 Examples
- A broken late bind: change record (bind, committed, by Book B, why); the compile finds it broken; a structural
  reason opens (flag up) and an incident opens on Book B with cause = that bind; a later fix (a rebind, a provider
  bound) closes the reason, the incident resolves with resolved by = that change, the flag drops.
- A notch to a broken version (C15): change record (notch, committed); the check fails; reason and incident as
  above, the remedy "notch back to X" in the summary; a notch back closes both.
- C16: window A opens `late_bind:A`; window B opens and closes `late_bind:B` only; A's end closes `late_bind:A`;
  no shared list, nothing left behind. Not an incident: it is a melder bug, fixed in code.

### 4.8 What is not an incident
- The gate's routine up and down (a bind, a notch, the next check) - nothing broke.
- Melder's own bookkeeping bugs (C16): fixed in code. Incidents are for what the dynamic world breaks (the line the
  owner drew on #273, 2026-12-12).

### 4.9 The agent's interface (later; #371 P2)
- List incidents by Book and status; read the recent change records; refusals and errors that name the reason
  and the change behind them.

### 4.10 Persistence (later; the owner's direction 8)
- Reasons re-derive from verdicts after a restore. Incidents (with their status and acknowledgements) and the change
  records cannot, so they are what the Crystallizer or a persistence connection would take.

### 4.11 Cost
- Nothing on the warm meld path; writes happen on state changes and at a change's end. Each queue has its own lock.
  The warm meld is measured before and after against #342's numbers.

### 4.12 Conjure and the two modes - after the owner's direction 11
As-is (0.2.8334), the same in both modes:
- Conjure runs the structural phases 1-4 and raises SpellbookValidationError if any spell is broken
  (`SpellbookCreationSystem.run_structural_phases`, spellbook_creation_system.py:1545-1591), then the resolution
  phases 5-11, and on a from-scratch compile raises SpellbookValidationError when the conduit's resolution has an
  ERROR diagnostic - graph-level errors with no spell id are attributed to every scoped spell
  (`_enforce_conduit_resolution_valid`, spellbook_creation_system.py:547-614; the call, 256-264). A full cache hit
  replays a bundle already enforced when it was built and does not re-raise. Nothing in `conjure`
  (spellbook_creation_system.py:211-301) branches on the mode for these failures.
- A failed conjure leaves no conduit, so today nothing "remains broken" after conjure in either mode.
Automatic mode - incidents impossible by construction:
- Once a non-dynamic Book has conjured, bind and scan are refused (`_bind_family_disabled_for_current_posture`,
  spellbook.py:4174-4196), `cleanup_spell` follows bind's refusal (spellbook.py:4198 onward), and notch,
  bind_inactive, link, sever, transfer, upgrade and policy changes require dynamic mode (conduit.py:2716, 2862,
  3634, 4347, 4621; the notch's check before its target is resolved). No structure changes after an automatic
  conjure, so nothing can break and no incident can arise. Automatic conjure keeps failing hard, as today.
Dynamic mode - the proposal (direction 11; not decided):
- A dynamic conjure no longer raises for a broken spell. The world comes up; the broken spell stays bound and
  broken, as a broken late bind has since #362 and a broken notch since C15; its reason holds the Book's flag up and
  its melds raise the validation report; melder opens an incident per broken spell, pinned to the Book, with the
  conjure's change id and the root cause from the verdict, and resolves it when the cause clears (a provider bound,
  the spell fixed or disposed, then a passing check).
- Decided (the owner, 2026-12-15): such a conjure returns its conduit, broken, and agents look up its incidents, so
  a lookup of a conduit's or Book's incidents is part of this work (a first slice of #371's P2).
- Open: conjure-time resolution errors. Phases 8-11 do not run when foundational resolution has errors, and a
  graph-level error (a cycle, coverage) names no spell. Which spells stay buildable, and how such an error is pinned
  and attributed, needs its own look before dynamic conjure stops raising for it.

### 4.13 Changes, the mediator and the two modes (under discussion, 2026-12-15)
The owner's considerations, not decided: conjure as a single change; change records pinned on the mediator so they
are managed automatically; and whether change records depend on the mode or treat both modes neutrally.
melder_0's view (a proposal):
- Conjure already is one change: it runs as its own transaction (`ChangeTransactionType.CONJURE`,
  conjure_transaction_strategy.py; started and ended at spellbook.py:9191-9214), so everything a dynamic conjure
  finds broken hangs off that one change id.
- The mediator writes the change record. Every root transaction ends in
  `TransactionMediator._finalize_root_session` (transaction_mediator.py:1051), on every exit path, where the request
  id, type, initiating identity, scopes, staged metadata and outcome are all known; the record is written there and
  the ChangeControlManager keeps the queue. No producer has to remember to report a change. Two gaps: `cleanup_spell`
  changes structure outside the mediator (the owner's ruling of 2026-12-12) and reports its record directly; checks
  (a meld, `validate_resolution()`) are not changes - they can resolve an incident but write no change record.
- Neutral across modes: record whatever the mediator admits, in both modes. An automatic frame only ever records
  its construction (the binds before conjure, the conjure), because its mutation verbs are refused afterwards. The
  mode then decides one thing only: what conjure does with breakage - raise in automatic, come up with incidents in
  dynamic. No other mode check is needed, because no other incident source exists in automatic.
- What conjure finds: an unresolved input is not breakage (it is a meld-time input) and opens nothing; a spell broken
  in the structural run opens one incident in dynamic mode (change: the conjure; root cause: its verdict); a
  graph-level resolution error (a cycle, coverage) keeps raising in both modes until it has been looked at.

## 5. Open questions
- Settled 2026-12-15 (direction 10): melder opens and resolves incidents; agents acknowledge and suppress.
- Whether a dynamic conjure with broken spells should come up (section 4.12) - melder_0's reading of direction 11,
  to confirm with the owner - and how conjure-time resolution errors (cycles, coverage) are handled.
- Retired verdicts (2.2 b): what a forgotten verdict means for each conduit that holds the lineage.
- How the change id reaches the producers: passed explicitly, or carried per thread.
- The initiator of a change record: melder knows Books and conduits, not agents; whether callers may attach an
  actor label.
- The queue's size ("a few hundred"), and retention for resolved incidents.
- Which problems are warnings (a never-melded spell holding the slow path, #342) and which are errors.
- One landing or two.

## 6. Strategy
1. Look further into the change manager with the owner (direction 7) and agree the design.
2. Patch documents under `system_docs/patches/active/` (architecture plus component patches for the RiskManager,
   the IncidentManager, the ChangeControlManager, the late bind and the meld gate) before any code.
3. One change, failing first with the GIL off: C16's probe as a component test; a broken late bind opens one
   incident on its Book and keeps the flag up, and fixing it resolves the incident and lowers the flag; a dynamic
   conjure with a broken spell comes up with one incident while an automatic conjure still raises; a change record
   per change; the warm meld measured.
4. Next: the agent read surface; failed transfers moved onto the new incident fields.
5. Later: persistence through the Crystallizer.
