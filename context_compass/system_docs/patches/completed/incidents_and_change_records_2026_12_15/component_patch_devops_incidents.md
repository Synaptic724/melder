# component_patch: DevOps Control Plane (IncidentManager, Incident, IncidentRecord, DevOpsManager)

## Metadata
- Patch ID: incidents_and_change_records_2026_12_15
- Component: DevOps Control Plane - `IncidentManager`, `Incident`, a new value record `IncidentRecord`, and the
  wiring in `DevOpsManager`: src/melder/aether/aetheric_frame/dev_ops/incident_manager/ and
  src/melder/aether/aetheric_frame/dev_ops/dev_ops_manager.py
- Status: draft - written before the code; part of the one change at 0.2.8335
- Created: 2026-12-15, by a subagent of melder_0 (synaptic_python_developer, reduced onboarding); revised the same
  day to architecture_patch.md as rewritten at 2026-12-15T20:30Z and the cross-file API melder_0 fixed. Code read at
  melder 0.2.8334; every claim about today cites the range read. Control flow:
  code_description_patch_incident_lifecycle.md.
- Conforms to architecture_patch.md Scope 3-4 and 7, Invariants 2-4 and 7-9, and Settled Choices 1, 2, 6, 9 and 13;
  nothing in them is re-decided here.

## 1. Purpose and Boundary
- Today the IncidentManager is a frame-local registry of `Incident` objects with one producer, a failed ownership
  transfer, and nothing that resolves an incident (incident_manager.py:18-72, 165-210;
  transfer_of_ownership.py:2490-2585; `Incident.resolve`, `acknowledge` and `suppress` have no caller in src, grep).
  It is descriptive: no policy, never read by meld (incident_manager.py:48-65).
- After this patch it keeps the incidents of a dynamic frame, each pinned to the Book that owns its lineage (a full
  check failing at resolution: the Book of the conduit whose check failed, melder_0's ruling of 2026-12-15): what
  broke (`spell_broken`), what is broken only because a spell it depends on is (`impacted_by_dependency`), and what
  a notch or a late bind made active that still owes its full check (`validation_required`), plus the transfer's two
  kinds. Melder opens them at its producers and resolves them when the RiskManager announces that a lineage is
  settled in a Book or left the frame; a dependent resolves with its root. It writes no verdict, reason or flag, and
  meld never reads it.
- Boundary (MUST): the IncidentManager's lock is a leaf. While holding it, it calls nothing outside itself and its
  own `Incident` objects - no RiskManager, SpellSystemStates, Spellbook, Spell or mediator. Producers compute what
  they pass (the owner Books, the dependent pairs, the root cause) and run the post-open check themselves.

## 2. Before and After

### Before
- `Incident` carries id, kind (free text), severity, status, `spell_index_id`, `root_ids`, summary and details
  (incident.py:83-93, 95-153). The status methods are plain setters: a resolved incident can be relabelled
  acknowledged, and tests pin that (incident.py:272-319; test_incident.py:153-170).
- No Book, cause, time, count, link or dedupe: every `create_incident` allocates a new `inc-N`
  (incident_manager.py:154-163, 198-210). `list_incidents` returns the live objects and matches status by identity
  (incident_manager.py:229-268).
- `DevOpsManager` builds the IncidentManager and the RiskManager side by side with no link, and cleans the
  IncidentManager first (dev_ops_manager.py:158-174, 201-206).

### After - `IncidentRecord` (new, incident_record.py)
- A detached, read-only, value-only record of one incident, `@dataclass(frozen=True, slots=True)`, a frozen value
  record like `DevopsFactRecord` (devops_information_registry.py:40-104). Agents receive it from
  `Conduit.list_incidents` (component_patch_conduit_runtime.md); melder never reads one back.
- Fields, in this order: `incident_id: str`, `kind: str`, `severity: str`, `status: str`, `summary: str`,
  `spellbook_id: str`, `spell_index_id: str`, `root_ids: Tuple[str, ...]`, `conduit_ids: Tuple[str, ...]`,
  `change_id: Optional[str]`, `found_by: Optional[str]`, `root_cause_code: Optional[str]`,
  `root_cause_details: Optional[str]`, `root_incident_id: Optional[str]`, `dependent_incident_ids: Tuple[str, ...]`,
  `occurrence_count: int`, `opened_at: float`, `last_seen_at: float`, `resolved_at: Optional[float]`,
  `resolved_by: Optional[str]`, `details: Dict[str, IncidentDetail]` declared `field(compare=False, hash=False)`.
- `severity` and `status` hold the enums' plain values; both are StrEnums (incident_severity.py:4, 48-51;
  incident_status.py:4, 52-55), so `record.status == "open"` and `record.status == IncidentStatus.open` both hold.
  The root cause is None only for `validation_required`, which names no failure.
- U10 settled - a precise value-only type for `details`, no `Any`. incident_record.py declares the module-scope type
  alias (a type alias, which the module-scope rule allows)
  `type IncidentDetail = Union[str, int, float, bool, None, List[IncidentDetail], Tuple[IncidentDetail, ...],
  Dict[str, IncidentDetail]]` and the pure static `IncidentRecord.value_details(details: Mapping[str, object]) ->
  Dict[str, IncidentDetail]`: an `Enum` member becomes its `.value` (checked first, since a StrEnum member is also a
  str), a list, tuple or dict is copied with its contents converted, a str, int, float, bool or None is kept, and
  anything else - or a dict key that is not a str - raises TypeError naming the key path. `Incident` stores its
  details through it, so a bad value fails at the producer's call; `to_record()` copies them again. The transfer's
  details pass: strings, bools, None, lists, tuples and dicts of those, and the `Existence` StrEnum member, which
  becomes its value (transfer_of_ownership.py:359-376, 628-711, 2535-2548; existence.py:4). `details` stays out of
  equality and hashing, so a record hashes by its other fields.
- Docstring: purpose, every field and its kind-dependence, the detachment and value-only guarantees,
  `AGENT_ACCESS: public` and an `AGENT_PURPOSE:` saying what an agent reads in it (the harvest grammar,
  _agent_documentation/_builder.py:25-39, 96-103). Registration: MELDER KERNEL - guarded. No cleanup: it holds no
  resource.

### After - `Incident`
- New keyword-only constructor arguments: `spellbook_id: str` (required, non-empty), `opened_at: float` (required),
  `root_cause_code`, `root_cause_details`, `conduit_ids`, `change_id`, `found_by`, `root_incident_id` (optional);
  `details` narrows to `Optional[Mapping[str, object]]`, stored through `IncidentRecord.value_details`. A new
  incident is open, with `occurrence_count` 1, `last_seen_at == opened_at`, no resolution and no dependents.
- New read-only properties, under the incident lock like today's (incident.py:191-270): `spellbook_id`,
  `conduit_ids` and `dependent_incident_ids` (tuple snapshots), `change_id`, `found_by`, `root_cause_code`,
  `root_cause_details`, `root_incident_id`, `occurrence_count`, `opened_at`, `last_seen_at`, `resolved_at`,
  `resolved_by`.
- Methods for the IncidentManager only (their docstrings say so; agents receive records, never an `Incident`):
  `_refresh(...)` (lifecycle O2), `_convert(...)` (lifecycle O3 and V2), `_add_dependent(incident_id)`,
  `_remove_dependent(incident_id)`, and `resolve(*, resolved_at: float, resolved_by: str)`, which replaces today's
  argument-less `resolve()` and changes nothing on an incident already resolved (the first resolution stands).
- Labels: `acknowledge()` and `suppress()` keep their names, stay idempotent and move freely between open,
  acknowledged and suppressed as today; on a resolved incident each raises RuntimeError naming it, because a status
  is one field and a label would reopen what only melder resolves (Invariant 3).
- `to_record() -> IncidentRecord`, built under the incident lock.

### After - `IncidentManager`
- Class constants (ClassVar, no module constants): `RESOLVED_RETENTION = 256`; the kinds `KIND_SPELL_BROKEN =
  "spell_broken"`, `KIND_IMPACTED_BY_DEPENDENCY = "impacted_by_dependency"` (the SpellState flag's name,
  spell_state.py:89) and `KIND_VALIDATION_REQUIRED = "validation_required"`; `FOUND_BY_MELD = "meld"` and
  `FOUND_BY_VALIDATE_RESOLUTION = "validate_resolution"`; `RESOLVED_WITH_ROOT = "root_resolved"`;
  `CAUSE_STRUCTURE_NOT_VALID = "STRUCTURE_NOT_VALID"` and `CAUSE_RESOLUTION_NOT_VALID = "RESOLUTION_NOT_VALID"`.
  The announced outcomes are the RiskManager's own `LINEAGE_SETTLED_VALIDATED` and `LINEAGE_SETTLED_REMOVED`, read,
  not copied.
- `open_broken_spell_incident(...) -> str` opens or refreshes the `spell_broken` root of (Book, lineage), converts a
  `validation_required` or `impacted_by_dependency` incident on that key into `spell_broken` in place, opens or
  refreshes an `impacted_by_dependency` incident for each (Book, lineage) pair in `dependents`, each pinned to its own
  Book, links both sides, and returns the root's id - one locked section (lifecycle O).
- `open_validation_required_incident(...) -> str` opens or refreshes `validation_required` (severity warning); a key
  holding `spell_broken` or `impacted_by_dependency` is left as it is and its id returned (lifecycle V).
- `create_incident(...)` stays the per-event path (no dedupe, outside the key) for the transfer's two kinds, now with
  the Book, the lineage (required), the root cause, the conduits and the change id (lifecycle P6).
- `on_lineage_settled(spellbook_id, lineage_id, outcome)` is the listener: "validated" resolves that Book's unresolved
  incidents of the lineage except dependents; "removed" with a Book (the lineage left that Book's buckets: a disposal,
  a transfer out) resolves that Book's incidents of every kind, and with None (the lineage left the frame) every
  Book's; then the dependents of every root it resolved resolve with it (`resolved_by="root_resolved"`); then
  retention (lifecycle S).
- `list_records(*, spellbook_id, status=None)` returns the Book's incidents as records, open first (lifecycle Q).
- `root_cause_of(spell, *, diagnostics=(), failure_code=None)` (static) names a root cause from the spell's Phase-4
  errors, else from the conduit's recorded ERROR diagnostics, else `failure_code` (None meaning
  `CAUSE_STRUCTURE_NOT_VALID`); the Spellbook's producers call it with the spell alone (lifecycle C).
- `get_incident` and `list_incidents` are unchanged and stay internal (live objects).

### After - `DevOpsManager`
- `__init__` registers `self._incident_manager.on_lineage_settled` through
  `self._risk_manager.add_lineage_settled_listener(...)` after constructing the RiskManager and before
  `spell_system_states.set_risk_manager(...)` (dev_ops_manager.py:158-174), so no announcement precedes the wiring.
  The plane keeps no state for it; the RiskManager holds the bound method as a borrowed callback.
- `cleanup` keeps its order, the IncidentManager first (dev_ops_manager.py:201-206). An announcement landing between
  its cleanup and the RiskManager's can only come from another thread, since the frame cleans SpellSystemStates first
  (aetheric_frame.py:364-370); it finds the IncidentManager cleaned and returns without effect (lifecycle S).
- The class docstring's owned-subsystems list and System Context say who opens and who resolves incidents and how an
  announcement reaches them; the `incident_manager` property is unchanged (dev_ops_manager.py:221-235).

## 3. Interface Deltas
```text
incident_record.py (new)
  type IncidentDetail = Union[str, int, float, bool, None, List[IncidentDetail], Tuple[IncidentDetail, ...],
                              Dict[str, IncidentDetail]]
  @dataclass(frozen=True, slots=True) class IncidentRecord: <the fields above>
      @staticmethod value_details(details: Mapping[str, object]) -> Dict[str, IncidentDetail]

incident.py
  Incident.__init__(incident_id, kind, severity, summary, *, spellbook_id: str, opened_at: float,
                    spell_index_id: Optional[str] = None, root_ids: Optional[Iterable[str]] = None,
                    details: Optional[Mapping[str, object]] = None, conduit_ids: Optional[Iterable[str]] = None,
                    change_id: Optional[str] = None, found_by: Optional[str] = None,
                    root_cause_code: Optional[str] = None, root_cause_details: Optional[str] = None,
                    root_incident_id: Optional[str] = None) -> None
  Incident.resolve(self, *, resolved_at: float, resolved_by: str) -> None      # was resolve(self) -> None
  Incident.to_record(self) -> IncidentRecord
  Incident.acknowledge(self) -> None / Incident.suppress(self) -> None          # now refuse a resolved incident

incident_manager.py
  open_broken_spell_incident(self, *, spellbook_id: str, spell_index_id: str, spell_id: str, spell_name: str,
                             summary: str, root_cause_code: str, root_cause_details: str,
                             change_id: Optional[str], found_by: Optional[str], conduit_ids: Sequence[str],
                             dependents: Sequence[Tuple[str, str]]) -> str
  open_validation_required_incident(self, *, spellbook_id: str, spell_index_id: str, spell_id: str,
                                    spell_name: str, summary: str, change_id: str,
                                    conduit_ids: Sequence[str]) -> str
  create_incident(self, *, kind: str, severity: IncidentSeverity, summary: str, spellbook_id: str,
                  spell_index_id: str, root_cause_code: str, root_cause_details: str,
                  root_ids: Optional[Iterable[str]] = None, details: Optional[Mapping[str, object]] = None,
                  conduit_ids: Sequence[str] = (), change_id: Optional[str] = None,
                  found_by: Optional[str] = None) -> Incident
  on_lineage_settled(self, spellbook_id: Optional[str], lineage_id: str, outcome: str) -> None
  list_records(self, *, spellbook_id: str,
               status: Optional[IncidentStatus] = None) -> Tuple[IncidentRecord, ...]
  @staticmethod root_cause_of(spell: Spell, *, diagnostics: Sequence[SystemDiagnostic] = (),
                              failure_code: Optional[str] = None) -> Tuple[str, str]
```
- Typing: `Optional`/`Union` only. `Spell` and `SystemDiagnostic` under `TYPE_CHECKING`; at runtime
  `SpellbookValidationError` (its `SUPERSEDED_BY` table; the module has no runtime melder import,
  spellbook_validation_error.py:1-8), `SystemDiagnosticSeverity` (its module imports only `Cleanable`,
  system_diagnostic.py:1-6) and `RiskManager` for its two outcome constants.
- Every new or changed method carries a rich docstring: purpose, contract, args, returns, raises, threading (the
  leaf lock) and lifecycle (manager-only callers where that applies).

## 4. State and Lifecycle Deltas
- New owned state under the existing RLock (incident_manager.py:100): `_unresolved_by_key: Dict[Tuple[str, str],
  str]` ((Book id, lineage id) -> incident id, the three keyed kinds); `_unresolved_ids_by_lineage: Dict[str,
  List[str]]` (lineage -> unresolved incident ids of every kind and Book, opening order); `_resolved_order:
  Deque[str]` (resolved ids, oldest first).
- Retention: after a settlement, while more than `RESOLVED_RETENTION` incidents are resolved, the oldest resolved
  one leaves `_incidents_by_id` and is cleaned. An unresolved incident is never dropped; a link to a dropped one stays
  an id string that `get_incident` answers with None.
- Cleanup stays idempotent and double-checked (incident_manager.py:108-139): clean every Incident first, then clear
  and `del` the three new indexes and the registry, zero the counter, `del` the borrowed registry, then `del` the
  lock. `Incident.cleanup` clears and deletes the new fields as it does today's (incident.py:155-189).
- Wiring lifetime: the RiskManager holds the listener from `DevOpsManager.__init__` until its own cleanup deletes it.

## 5. Failure Mode Deltas
- `open_broken_spell_incident`: ValueError, before anything changes, for an empty `spellbook_id`, `spell_index_id`,
  `spell_id`, `spell_name`, `summary` or `root_cause_code`, a dependent pair with an empty member, or unless exactly
  one of `change_id` and `found_by` is a non-empty string. `open_validation_required_incident`: ValueError for an
  empty argument. `create_incident`: ValueError for an empty `spellbook_id`, `spell_index_id` or `root_cause_code`,
  plus today's checks (incident.py:135-140); TypeError from `value_details`. All: RuntimeError (`check_cleaned`,
  cleanable.py:140-155) after cleanup.
- `on_lineage_settled`: returns without effect once the manager is cleaned - documented, the one non-throwing
  method, because an announcement can race frame teardown. ValueError for an empty lineage id, an outcome other than
  the two, "validated" without a Book id, or an empty-string Book id - a RiskManager bug; the RiskManager logs a
  listener's error at ERROR and goes on (its patch). An unknown lineage is a no-op.
- `list_records`: ValueError for an empty `spellbook_id`; TypeError for a `status` that is neither None nor an
  `IncidentStatus`; RuntimeError after cleanup.
- `root_cause_of`: never raises for a missing cause (it falls back to `failure_code`); RuntimeError only when a
  diagnostic it reads was cleaned by a concurrent `record_diagnostics` (conduit_resolution_state.py:651-658;
  system_diagnostic.py:139-155).
- Labels: RuntimeError on a resolved incident.
- No error in these paths is swallowed. Each producer's recording sits in a documented best-effort broad `except`
  (Invariant 9): a producer that raises its own error adds the failure to it as a note; one that raises nothing logs
  it at ERROR through its own logger (U15 settled; lifecycle P).

## 6. Dependency and Ordering Constraints
- On the RiskManager (the DevOps Control Plane patch, another author), names fixed by melder_0:
  `add_lineage_settled_listener(listener: Callable[[Optional[str], str, str], None])`, called as
  `(spellbook_id, lineage_id, outcome)` with its lock released - "validated" with the Book's id when the lineage has
  no open structural, spell-level or root-level reason left in that Book; "removed" with the Book's id when the
  lineage leaves that Book's buckets (`unregister_spell`: a disposal, which unregisters before `unregister_index`,
  spellbook.py:899-900, or a transfer out), and with None when it leaves the frame (CLEANED) - its constants
  `LINEAGE_SETTLED_VALIDATED` and `LINEAGE_SETTLED_REMOVED`, and
  `lineage_has_open_reason(spellbook_id, lineage_id) -> bool`, which producers call to keep only the dependents with
  an open reason in their own Book (Scope 3) and for their post-open check.
- On SpellSystemStates (same patch): `dependents_of(index_ids) -> Set[str]` (read-only, edges and contract
  consumers, seeds excluded) and `owner_spellbook_id(index_id) -> Optional[str]`, both called by producers, never by
  this manager.
- Lock order: the listener runs with the RiskManager lock released; producers call in under a spell's window and
  lock (the meld gate) or a Book's lock. All of it is safe because this lock is a leaf. Inside, the order is manager
  lock, then incident lock; an agent's label takes the incident lock alone.
- Producers (lifecycle P): the late bind and the notch (Spellbook Core patch, its call sites), the meld gate
  (component_patch_meld_resolution_runtime.md), `validate_resolution()` (component_patch_conduit_runtime.md), the
  transfer (lifecycle P6). Order of work: the record, `Incident`, the manager, the wiring, then the producers.

## 7. Validation Expectations
Failing first, every run with the GIL off (`.venv_new/Scripts/python.exe -X gil=0 -m pytest <files> -q`).
Deterministic: times are asserted by relation (`opened_at <= last_seen_at <= resolved_at`), never by value. Not run.
- Unit, tests/unit/melder/aether/dev_ops/incident_manager/: a root opens with every field; the same key refreshes
  (same id, count 2, the root cause replaced, an empty change id filled, conduit ids added); another Book's key opens
  another; the owner's example - one root and five dependents, two of them in another Book, opens six incidents each
  on its own Book, linked both ways, and a second call refreshes all six; `validation_required` converts into
  `spell_broken` keeping id and change id, and a dependent converts and leaves its former root's list; a
  `validation_required` request on a `spell_broken` key changes nothing and returns its id; argument errors leave
  nothing behind; "validated" resolves that Book's incidents but no dependent, "removed" with a Book resolves that
  Book's of every kind and with None every Book's, and each resolves the root's dependents with `root_resolved`; a
  repeated announcement is a no-op; nothing happens after cleanup; labels keep an incident unresolved and raise on a
  resolved one; 257 settlements drop and clean the oldest
  resolved and keep 300 unresolved; records are ordered open, acknowledged, suppressed, resolved and by opening
  within each, refuse assignment (FrozenInstanceError) and do not follow a later refresh; `value_details` turns the
  `Existence` member into its value and refuses an object; `root_cause_of` picks the first error not superseded,
  then a diagnostic naming the spell, then the first ERROR diagnostic, then `failure_code`, and `root_cause_of(spell)`
  alone works for a broken spell.
- The tests that pin today's permissive transitions, the argument-less `resolve()` and `create_incident` without the
  new arguments change with the contract (test_incident.py:125-170; the manager tests).
- Unit, tests/unit/melder/aether/dev_ops/test_dev_ops_manager.py: an announcement from the constructed RiskManager
  reaches the IncidentManager; one after the IncidentManager's cleanup changes nothing and raises nothing; the
  outcomes accepted are the RiskManager's two constants.
- Concurrency (GIL off): N threads opening one key leave one incident with count N; opens racing settlements end with
  every incident either resolved or unresolved on its key, never both.
- mypy accepts the recursive `type IncidentDetail` alias (mypy 2.4.1 is installed, pyproject.toml:109).

## 8. Unknowns and Open Decisions
- U7 Transfer incidents are recorded per failure (no dedupe) and resolve when their Book announces the lineage
  settled, like every kind but the dependents; a critical one whose version was left in the target Book then
  resolves though its repair may still be owed.
- U11 Labels refuse a resolved incident; tests pin the opposite today (test_incident.py:153-170).
- U12 Producers reach this manager and the RiskManager through `DevOpsManager`'s properties, which take the plane
  lock (dev_ops_manager.py:234-235); `close_and_wait_conduit` holds that lock across a ticket drain
  (dev_ops_manager.py:447-452) and has no caller in src (grep). A future caller would make a ticketed producer wait.
- U17 `SpellState.has_open_incident` and the change reasons `incident_opened` / `incident_resolved` keep no producer
  (spell_state.py:99; spell_state_change_reason.py:91-92).
- U20 `type IncidentDetail` would be the first PEP 695 alias in src (grep finds no `type X = ...`); a
  `TypeAlias` with quoted self-references is the alternative.
- U21 A dependent key holding `validation_required` is left as it is when a root lists it (no kind fits both); its
  owed full check, failing only on the broken root, converts nothing (lifecycle C4, settled), so it stays
  `validation_required` until its root is fixed and its own full check passes.
