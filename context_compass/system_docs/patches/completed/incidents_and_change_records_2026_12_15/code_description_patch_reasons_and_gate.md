# code_description_patch: the reasons and the gate (RiskManager)

## Metadata
- Patch ID: incidents_and_change_records_2026_12_15
- Component: DevOps Control Plane - `RiskManager`, the verdict publishers that feed it (`SpellSystemState`,
  `ConduitResolutionState`) and the registry (`SpellSystemStates`: verdict retirement, the dependents walk, the
  owner-Book read)
- Created: 2026-12-15, written before the code; code read at melder 0.2.8334 (codex_features2)
- Revised: 2026-12-15, to architecture_patch.md as rewritten at 20:30Z and melder_0's fixed cross-file API: the
  per-Book "lineage settled" announcement replaces the structural-only one; `lineage_has_open_reason`,
  `dependents_of` and `owner_spellbook_id` added; `refresh_spellbook_flag` removed with its only caller; the
  `spell:<id>` hygiene decided; CONFLICT 1-4 of the first draft settled by the owner.
- Version: part of the one change at 0.2.8335 (architecture_patch.md, Metadata)
- Companion: component_patch_devops_control_plane.md (interfaces, state and failure deltas, ordering, validation).
  The Spellbook side (the plain setter, the window's start and end) and the incidents side (the listener's
  consumer) are other patches (architecture_patch.md, Changed-Components Matrix).
- Path abbreviations (under src/melder/aether/):
  - `rm` aetheric_frame/dev_ops/risk_manager/risk_manager.py
  - `ss` aetheric_frame/dev_ops/spell_system_states/spell_system_state.py
  - `sss` aetheric_frame/dev_ops/spell_system_states/spell_system_states.py
  - `crs` aetheric_frame/dev_ops/spell_system_states/conduit_resolution_state.py
  - `dom` aetheric_frame/dev_ops/dev_ops_manager.py; `af` aetheric_frame/aetheric_frame.py
  - `im` aetheric_frame/dev_ops/incident_manager/incident_manager.py
  - `sb` spellbook/spellbook.py; `scs` spellbook/spellbook_creation_system.py
  - `p4`, `cp5`, `p6`: spellbook/spell_compiler/phases/compiler_phase_4.py, compiler_phase_5.py, compiler_phase_6.py
  - `svs` spellbook/spell_compiler/system/spell_system_validation_system.py; `meld` conduit/meld/meld.py
  - `rbb` spellbook/spell_compiler/system/spell_system_root_blueprint_builder.py
  - `scsys` spellbook/spell_compiler/spell_compiler_system.py
  - `tr` conduit/conduit_ward/transfer/transfer_of_ownership.py
  - `snap` spellbook/spell_compiler/structural_snapshot/structural_snapshot.py
  - "the map": context_compass/artifacts/validation_flag_events_20261215/flag_paths_map_0_2_8334.md

## Trigger Justification
- Concurrency semantics: the Book's flag is computed and written under the RiskManager's lock. Today it is computed
  from a copy and written outside every lock, so two refreshes can land out of order (rm:719-736).
- Key semantics: spell-level and root-level resolution verdicts get separate keys; a late-bind window becomes a
  reason; a retired verdict reopens the resolution reason of every conduit that tracks its lineage.
- A new announcement: a lineage that has nothing left to check in a Book, or that left the frame.
- Error semantics: seven publisher sites and the seeding stop swallowing errors.

## Today (0.2.8334), as read
- One bucket per conduit holds `lineages`, `risky_structural` and `risky_resolution` (rm:65-90); any validity that
  is not `valid`, None included, is risky (rm:774-786).
- Every resolution verdict reaches one callback, `on_resolution_validity_change` (crs:29-42; spell level
  crs:320-325, 375-385; root level crs:478-483, 533-543), which folds it onto the lineage id, or onto `spell:<id>`
  when the id names no registered state (rm:491-496, 582-599). A spell-level and a root-level verdict for one id
  share a key: the last write wins.
- `_refresh_spellbook_flag` copies the union of the sets under the lock, tests it against `non_resolvable_index_ids`
  outside the lock and calls the Book's setter outside every lock, swallowing its error (rm:724-736); the setter ORs
  in the Book's late-bind pin (sb:8105-8133). `refresh_spellbook_flag`'s only caller is the window end
  (sb:6357-6367).
- `on_structural_validity_change` copies the holders under the lock, then updates and refreshes each holder in
  separate lock holds (rm:456-462).
- Seeding swallows lookup errors (rm:558-567); `_register_spell_risk` swallows a failed read of the selected id
  (rm:539-542).
- Retirement notifies nobody, by design (crs:577-583; sss:1490-1497, 1527-1562).
- The publishers swallow callback errors: ss:448-451, 544-547, 793-796; crs:322-325, 378-385, 480-483, 536-543.
- The RiskManager holds no logger (rm:174-180). Only `refresh_spellbook_flag` calls `check_cleaned` (rm:430), though
  the class docstring promises it for every public method (rm:126-127).

## Reasons (per conduit bucket)
| Reason | Key | Opened by | Closed by |
|---|---|---|---|
| structural | lineage id | a non-valid structural event; seeding from live state | a valid structural event; `unregister_spell` |
| spell-level resolution | lineage id or `spell:<id>` | a non-valid spell-level event; seeding from the spell-level verdict; a retirement | a valid spell-level event for the key; `unregister_spell`; a registration drops `spell:<selected id>` |
| root-level resolution (NEW) | lineage id or `spell:<id>` | a non-valid root-level event only - a published root verdict, the notch's mark among them (sb:4691-4704); never seeded, never reopened by a retirement | a valid root-level event for the key; `unregister_spell`; a registration drops `spell:<selected id>` |
| late-bind window (NEW) | the window's request id | `open_window_reason` | `close_window_reason` with that id; `unregister_conduit` (teardown) |

- Keys are folded onto the lineage as today (rm:493-494), per level (architecture_patch.md, scope 1).
- `risky_structural` and `risky_resolution` keep their names; `risky_resolution` now holds the spell level only.
  `_ConduitRiskState` gains `risky_root_resolution: Set[str]`, `open_windows: Set[str]` and `spellbook_id: str` (the
  Book's public `id`, write-once, sb:2142-2167, captured at `register_conduit`), all in `__slots__` (rm:65-90).
- A "lineage key" is a key without the `spell:` prefix (rm:494 builds `spell:<id>`; lineage ids are index ids).

## The Gate
```text
_validation_required_locked(state) -> bool                       # caller holds _lock
    if state.open_windows:
        return True                                              # a window reason is never excluded
    if not (state.risky_structural or state.risky_resolution or state.risky_root_resolution):
        return False
    keys = state.risky_structural | state.risky_resolution | state.risky_root_resolution
    return not keys <= self._spell_system_states.non_resolvable_index_ids    # lock-free read, sss:677-710

_write_flag_locked(state) -> None                                # caller holds _lock
    state.spellbook._set_spellbook_validation_required(self._validation_required_locked(state))
```
- The exclusion is today's (rm:738-772): a lineage key whose index carries `SpellState.non_resolvable` is left out,
  at either level; a `spell:<id>` key and a window reason never are.
- Computed from the sets at every write, not kept as a count: the exclusion set changes without a reason event
  (sss:570-592; architecture_patch.md, scope 1).
- The setter is a plain store - no lock, no callback, no pin (the Spellbook's patch) - so the RiskManager's lock is
  the only lock held while it runs, and it cannot raise for a live Book.

## Lineage Settled (the announcement)
- Open in a Book: lineage L is open in Book B when some bucket whose `spellbook_id` is B holds L in its structural,
  spell-level or root-level set. Window reasons and `spell:<id>` keys are not lineage reasons; the `non_resolvable`
  exclusion is not applied (it decides the flag, not whether a reason is open).
- `RiskManager.LINEAGE_SETTLED_VALIDATED = "validated"` is announced as `(B, L, "validated")` when a change leaves L
  with no open reason in B and L was open in B before the change.
- `RiskManager.LINEAGE_SETTLED_REMOVED = "removed"` is announced as `(None, L, "removed")` when L's structural
  validity becomes `CLEANED` (it left the frame, sss:1407-1415), whether or not a bucket tracks it; and as
  `(B, L, "removed")` when `unregister_spell` leaves no bucket of Book B tracking L in its `lineages` (L left the
  Book: a disposal, a transfer out), instead of the `validated` test (settled by melder_0, 2026-12-15; CONFLICT 7).
- A Book's buckets are found through a new map, `_conduits_by_spellbook: Dict[str, Set[str]]`, kept with
  `_conduit_states` under the lock.
```text
_lineage_open_in_book_locked(spellbook_id, lineage_id) -> bool   # caller holds _lock
    for conduit_id in _conduits_by_spellbook.get(spellbook_id, ()):
        state = _conduit_states[conduit_id]
        if (lineage_id in state.risky_structural or lineage_id in state.risky_resolution
                or lineage_id in state.risky_root_resolution):
            return True
    return False

The transition test, inside the lock hold that applies a change able to close a lineage reason:
    before = {pair for pair in candidates if _lineage_open_in_book_locked(*pair)}   # pair = (book id, lineage)
    ... apply the change; _write_flag_locked(state) for every bucket changed ...
    settled = [pair for pair in before if not _lineage_open_in_book_locked(*pair)]
then, with the lock released: _announce(book_id, lineage_id, LINEAGE_SETTLED_VALIDATED) for each settled pair
```

| Entry point | Candidate pairs | Lock holds |
|---|---|---|
| `on_structural_validity_change(L, valid)` | (holder's book, L) for every holder of L | one |
| `on_resolution_validity_change(c, id, v)` / `on_root_resolution_validity_change` with v valid and a lineage key | (c's book, key) | one |
| `register_spell(c, spell)` | (c's book, L) | the apply hold (the second) |
| `unregister_spell(c, spell)` | (c's book, L): `removed` when no bucket of that Book tracks L afterwards, else the `validated` test | one |
| `register_conduit` replacing a bucket | (book, L) for every lineage key in the replaced bucket's three sets | before: the pop hold; after: the final hold |
| `on_structural_validity_change(L, CLEANED)` | none; announces `(None, L, "removed")` | after the hold |
| non-valid events, retirement, window calls, `unregister_conduit` | none (they only open, or are teardown) | - |

- A Book whose lineage is open only through `spell:<id>` keys or windows never had L open; nothing is announced.
- Producers read the same predicate through `lineage_has_open_reason(spellbook_id, lineage_id)` right after they open
  an incident, so a reason that closed before the incident existed cannot leave it open, and before they name a
  dependent, which they name only when its lineage has an open reason in its own Book (architecture_patch.md,
  scope 3).

## Control Flow
```text
register_conduit(conduit_id, spellbook)
    check_cleaned()                                              # NEW
    if not conduit_id or spellbook is None: return               # as now
    with _lock:
        previous = _pop_conduit_locked(conduit_id)               # unregister_conduit's body, extracted; also
                                                                 # drops the conduit from _conduits_by_spellbook
        state = _ConduitRiskState(spellbook)                     # spellbook_id = spellbook.id
        before = set()
        if previous is not None:
            state.open_windows.update(previous.open_windows)     # NEW: an open window survives a re-registration
            before = {(previous.spellbook_id, key) for key in previous's three sets if key is a lineage key}
        _conduit_states[conduit_id] = state                      # as now: the bucket exists before the seeding,
        _conduits_by_spellbook[state.spellbook_id].add(conduit_id)    # so a spell registered meanwhile reaches it
    seeded = False
    try:
        for spell in _iter_spellbook_spells(spellbook):          # CHANGED: raises, never swallows
            _register_spell_risk(conduit_id, spell, publish=False)    # no flag write, no announcement per spell
        seeded = True
    finally:
        if not seeded:                                           # NEW: a partial bucket never writes the flag
            with _lock:
                if _conduit_states.get(conduit_id) is state:     # not a newer registration's bucket
                    _pop_conduit_locked(conduit_id)
                    spellbook._set_spellbook_validation_required(True)   # the safe value
    with _lock:                                                  # reached only when the seeding completed
        if _conduit_states.get(conduit_id) is not state: return  # replaced meanwhile; that registration writes
        _write_flag_locked(state)
        settled = [pair for pair in before if not _lineage_open_in_book_locked(*pair)]
    _announce_settled(settled)

_iter_spellbook_spells(spellbook) -> List[Spell]                 # CHANGED: no try/except, no None guards
    return list(spellbook._spells.values()) + every value of every map in spellbook._contracted_spells.values()
                                                                 # a live Book always holds both dicts (sb:356, 374)

unregister_conduit(conduit_id)                                   # teardown: announces nothing (see Edge)
    check_cleaned()                                              # NEW
    if not conduit_id: return
    with _lock: _pop_conduit_locked(conduit_id)                  # its reasons, windows included, go with it

register_spell(conduit_id, spell)
    check_cleaned()                                              # NEW
    _announce_settled(_register_spell_risk(conduit_id, spell, publish=True))

_register_spell_risk(conduit_id, spell, *, publish) -> List[Tuple[str, str]]   # CHANGED (rm:501-548)
    if not conduit_id or spell is None: return []
    lineage_id = _resolve_lineage_id(spell); if not lineage_id: return []
    with _lock:                                                  # hold 1, as now (rm:531-544)
        state = _conduit_states.get(conduit_id); if state is None: return []
        track lineage_id in state.lineages and _lineage_conduits
        spell_id = spell.spell_index.selected_spell_id           # CHANGED: no broad except (rm:539-542)
        if spell_id:
            state.risky_resolution.discard("spell:" + spell_id)  # as now
            state.risky_root_resolution.discard("spell:" + spell_id)   # NEW: both levels
    structural = _get_structural_validity(spell)                 # outside _lock, as now (state lock)
    resolution = _get_resolution_validity(conduit_id, spell)     # outside _lock (registry, conduit-state locks)
    with _lock:                                                  # hold 2: CHANGED, both updates in one hold
        state = _conduit_states.get(conduit_id); if state is None: return []
        pair = (state.spellbook_id, lineage_id)
        before = {pair} if publish and _lineage_open_in_book_locked(*pair) else set()
        add or discard lineage_id in state.risky_structural by _is_risky(structural)
        add or discard lineage_id in state.risky_resolution by _is_risky(resolution)   # spell level; no root seed
        if not publish: return []
        _write_flag_locked(state)
        return [p for p in before if not _lineage_open_in_book_locked(*p)]

unregister_spell(conduit_id, spell)
    check_cleaned()                                              # NEW
    if not conduit_id or spell is None: return; lineage_id = _resolve_lineage_id(spell); if not lineage_id: return
    with _lock:
        state = _conduit_states.get(conduit_id); if state is None: return
        pair = (state.spellbook_id, lineage_id); before = {pair} if _lineage_open_in_book_locked(*pair) else set()
        ... as now (rm:389-396), plus state.risky_root_resolution.discard(lineage_id)   # NEW
        state.risky_resolution.discard("spell:" + spell.spell_id)        # NEW (decided): spell_id outlives cleanup,
        state.risky_root_resolution.discard("spell:" + spell.spell_id)   # spellbook/spell.py:488, 699-701
        _write_flag_locked(state)                                # CHANGED: in the same hold
        left_book = no bucket of pair[0] (via _conduits_by_spellbook) holds lineage_id in its lineages
        settled = [] if left_book else [p for p in before if not _lineage_open_in_book_locked(*p)]
    if left_book: _announce(pair[0], lineage_id, LINEAGE_SETTLED_REMOVED)   # NEW: L left the Book (CONFLICT 7)
    _announce_settled(settled)

on_structural_validity_change(lineage_id, validity)
    check_cleaned()                                              # NEW
    if not lineage_id: return
    with _lock:                                                  # CHANGED: one hold covers every holder
        holders = the live buckets of _lineage_conduits.get(lineage_id, ())
        candidates = {(s.spellbook_id, lineage_id) for s in holders} if validity is SpellValidity.valid else set()
        before = {pair for pair in candidates if _lineage_open_in_book_locked(*pair)}
        for state in holders:
            add or discard lineage_id in state.risky_structural by _is_risky(validity)
            _write_flag_locked(state)
        settled = [pair for pair in before if not _lineage_open_in_book_locked(*pair)]
    _announce_settled(settled)                                   # NEW
    if validity is SpellValidity.CLEANED:
        _announce(None, lineage_id, LINEAGE_SETTLED_REMOVED)     # NEW

on_resolution_validity_change(conduit_id, spell_id, validity)   # spell level: crs set_spell_validity, bulk_...
    check_cleaned()                                              # NEW
    if not conduit_id or not spell_id: return                    # as now
    key = _resolve_lineage_id_from_spell_id(spell_id) or "spell:" + spell_id     # as now, outside _lock
    with _lock:
        state = _conduit_states.get(conduit_id); if state is None: return
        closing = not _is_risky(validity) and key is a lineage key
        pair = (state.spellbook_id, key)
        before = {pair} if closing and _lineage_open_in_book_locked(*pair) else set()
        add or discard key in state.risky_resolution by _is_risky(validity)
        _write_flag_locked(state)                                # CHANGED: under _lock
        settled = [p for p in before if not _lineage_open_in_book_locked(*p)]
    _announce_settled(settled)

on_root_resolution_validity_change(conduit_id, root_id, validity)   # NEW; crs set_root_validity, bulk_...
    the same, on state.risky_root_resolution

on_resolution_verdicts_retired(lineage_id)                       # NEW; sss._forget_resolution_verdicts_locked
    check_cleaned()
    if not lineage_id: return
    with _lock:
        for each live bucket of _lineage_conduits.get(lineage_id, ()):
            state.risky_resolution.add(lineage_id)               # back to "waiting for a check"
            _write_flag_locked(state)
                                                                 # opening a reason announces nothing

open_window_reason(conduit_id, window_id)                        # NEW, fixed name: the window's start
    check_cleaned(); _require_text_id("conduit_id", conduit_id); _require_text_id("window_id", window_id)
    with _lock:
        state = _conduit_states.get(conduit_id)
        if state is None: return                                 # no bucket: before conjure, or after teardown
        state.open_windows.add(window_id)
        _write_flag_locked(state)

close_window_reason(conduit_id, window_id)                       # NEW, fixed name: the window's end
    the same with state.open_windows.discard(window_id)

lineage_has_open_reason(spellbook_id, lineage_id) -> bool        # NEW, fixed name
    check_cleaned(); _require_text_id("spellbook_id", spellbook_id); _require_text_id("lineage_id", lineage_id)
    with _lock:
        return _lineage_open_in_book_locked(spellbook_id, lineage_id)

add_lineage_settled_listener(listener)                           # NEW, fixed name: DevOpsManager at construction
    check_cleaned()
    if not callable(listener): raise TypeError(...)
    with _lock:
        if listener not in _lineage_settled_listeners:
            _lineage_settled_listeners = _lineage_settled_listeners + (listener,)  # replaced whole, never mutated

refresh_spellbook_flag                                           # REMOVED with its only caller (sb:6357-6367)

_refresh_spellbook_flag(conduit_id)                              # CHANGED (rm:698-736); internal
    with _lock:
        state = _conduit_states.get(conduit_id); if state is None: return
        _write_flag_locked(state)

_announce_settled(pairs)                                         # NEW; never under _lock
    for spellbook_id, lineage_id in pairs: _announce(spellbook_id, lineage_id, LINEAGE_SETTLED_VALIDATED)

_announce(spellbook_id, lineage_id, outcome)                     # NEW; never under _lock
    for listener in _lineage_settled_listeners:                  # one read of the immutable tuple
        try:
            listener(spellbook_id, lineage_id, outcome)
        except Exception:                                        # documented best-effort logging (see below)
            _logger.error("Lineage-settled listener failed for <lineage> in <book> (<outcome>); the gate is "
                          "unaffected.", "_announce", exc_info=True)

_require_text_id(name, value)                                    # NEW private static helper
    TypeError when value is not a str; ValueError when it is empty or whitespace
```

```text
SpellSystemState.set_validity, clear_dirty, _republish_validity  (ss:443-451, 788-796, 536-547)
    ... unchanged up to the publish ...
    callback(index_id, validity)                                 # CHANGED: no try/except; an error propagates

ConduitResolutionState.set_spell_validity, bulk_set_spell_validity       (crs:320-325, 375-385)
    callback(conduit_id, spell_id, validity)                     # CHANGED: no try/except; a bulk publish stops
                                                                 # at the first entry that raises
ConduitResolutionState.set_root_validity, bulk_set_root_validity         (crs:478-483, 533-543)
    if self._risk_manager is not None:                           # attached later by the registry (crs:801-809)
        self._risk_manager.on_root_resolution_validity_change(conduit_id, root_id, validity)  # CHANGED: own callback

SpellSystemStates._forget_resolution_verdicts_locked(spell_id, *, lineage_id, change_reason)   (sss:1527-1562)
    for each live conduit state: forget_spell(spell_id, change_reason=change_reason)          # as now
    if lineage_id and self._risk_manager is not None:
        self._risk_manager.on_resolution_verdicts_retired(lineage_id)       # NEW: under the registry lock
    callers: register_index (sss:496-499) and both branches of unregister_index (sss:1355-1358, 1392-1396) pass
    lineage_id=index_id; forget_spell_resolution_verdicts (sss:1518-1525) passes the lineage its spell-id map names
    for the id (state.spell_index_id under the registry lock), or None for an unknown id

SpellSystemStates.dependents_of(index_ids: Iterable[str]) -> Set[str]            # NEW, fixed name; read-only
    check_cleaned()
    seeds = {index_id for index_id in index_ids if index_id}
    if not seeds: return set()
    with _lock:
        check_cleaned()
        edge_reached, contract_reached = _walk_dependents_locked(seeds)
        return {i for i in (edge_reached | contract_reached) - seeds if i in _states_by_index_id}

SpellSystemStates._walk_dependents_locked(seeds) -> Tuple[Set[str], Set[str]]   # NEW: sss:1149-1171 extracted
    the worklist over direct_dependents and the contract consumers of each reached index's binding key, every
    Book, each index visited once; returns (edge_reached, contract_reached); marks nothing
SpellSystemStates._mark_dependents_locked(seeds)                                 # CHANGED: calls the walk, then
    marks exactly as now (sss:1173-1189)                                         # one traversal, two users

SpellSystemStates.owner_spellbook_id(index_id: str) -> Optional[str]             # NEW, fixed name
    check_cleaned()
    if not index_id: return None
    with _lock:
        check_cleaned()
        return _index_owner_spellbook_id.get(index_id)          # written at sss:501-508, popped at sss:1377-1378
```

## Lock Rules
- Order: registry lock -> RiskManager lock -> nothing. Under its lock the RiskManager reads
  `non_resolvable_index_ids` (no lock, sss:709-710), its own maps and the Book's setter (a plain store); nothing else.
- The RiskManager takes the registry lock only with its own lock released, as today: `_resolve_lineage_id_from_spell_id`
  -> `get_by_spell_id` (rm:595-599, sss:624-629) and `_get_resolution_validity` -> `get_conduit_resolution_state`
  (rm:634, sss:1256-1259). The docstring line "the manager never takes the registry lock" (rm:711-714) is corrected
  to "never while holding its own lock".
- The registry calls `on_resolution_verdicts_retired` under its own lock - the order `register_index` already uses
  for the gate it publishes (sss:443-446, 526). That call opens reasons only, so it announces nothing.
- `lineage_has_open_reason` reads under the RiskManager lock; `dependents_of` and `owner_spellbook_id` read under the
  registry lock (the walk takes each state's lock inside it, registry -> state, as `_mark_dependents_locked` does,
  ss:257-269; sss:1113-1116). None of the three calls out.
- Listeners run with the RiskManager lock released, on the publishing thread, in registration order. The `valid`
  and `CLEANED` structural publications read here are made outside the registry lock (Phase 4 after
  `get_by_index_id` returns, p4:154-177; `unregister_index` after its locked section, sss:1407-1415), and the
  resolution publishers run outside it too (sss:1606-1607, 1635-1636, 1664-1665, 1691-1692; meld:1835-1850;
  sb:4691-4704); the registry's own publications under its lock are `gated` (sss:523-532). A listener may call any
  RiskManager or registry read; it must not hold its own lock across a call into either.

## Edge and Error Semantics
| Site | Callers (read) | Logger at the site | Decision |
|---|---|---|---|
| ss:448-451 `set_validity` | Phase 4 (p4:159-177); the gate of `register_index` under the registry lock (sss:526) | none (ss:98-110) | propagate |
| ss:544-547 `_republish_validity` | `register_index` under the registry lock (sss:529-532) | none | propagate |
| ss:793-796 `clear_dirty` | Phase 4 (p4:164) | none | propagate |
| crs:322-325 `set_spell_validity` | the meld gate (meld:1846-1850); the notch seam (sb:4691-4699) | none (crs:124-135) | propagate |
| crs:378-385 `bulk_set_spell_validity` | Phase 6's recorder (svs:251-255) | none | propagate; stops at the first raising entry |
| crs:480-483 `set_root_validity` | the meld gate (meld:1840-1844); the notch seam (sb:4700-4704) | none | propagate |
| crs:536-543 `bulk_set_root_validity` | Phase 6's recorder (svs:256-260) | none | propagate; stops at the first raising entry |
| rm:558-567 `_iter_spellbook_spells` | `register_conduit` via `_register_conduit_with_risk_manager` (sb:8135-8153) | none in the RiskManager; the Spellbook wrapper logs at ERROR with exc_info (sb:8146-8153) | propagate, after removing the new bucket and writing the flag True |
| rm:539-542 `_register_spell_risk` | `register_spell`, `register_conduit` | none | propagate |
| rm:733-736 the setter call | every refresh | none | gone: the setter is a plain store under the lock |

- Why propagate: no publisher site has a logger (ss:98-110, crs:124-135; the registry has none, sss:144-162), and
  giving one to every per-index and per-conduit state object adds an owned resource per object on a path that, after
  this change, raises only on a bug. A swallowed failure here is the silent drop the trace found (map B5 d). Phase
  6's recorder, which today swallows what these sites raise (svs:250-267), propagates too
  (component_patch_spell_compiler.md).
- What the RiskManager can still raise into a publisher: RuntimeError after its own cleanup (`check_cleaned`, now on
  every public method); RuntimeError from `non_resolvable_index_ids` after the registry's cleanup (sss:709);
  AttributeError when the registry's spell-id map names a cleaned state (the map's C5: sss:492 maps every selected
  id, sss:1369-1370 pops only the current one, ss:214-228 reads under a deleted lock). No orderly teardown reaches the
  first two: the frame cleans its conduits, then the registry, then DevOps (af:322-370), and neither cleanup
  publishes (sss:240-340, rm:235-247).
- Listener failures are logged at ERROR with exc_info through the RiskManager's new logger, and the next listener
  still runs; the gate was written before the announcement. Reason: incidents are descriptive and must not perturb
  resolution (im:48-65); a raise would fail the Phase 4 or meld that published the verdict. This is the only broad
  `except Exception` these files add - the announcement's, one of the two documented best-effort kinds invariant 9
  allows (the other is the producers' incident recording, in their patches).
- A bulk publish that raises at entry k leaves entries after k stored on the conduit state but unpublished; the error
  propagates to the pass's caller.
- A gate that raises inside `register_index` (sss:526) leaves its dirty mark (sss:527) and republish (sss:529-532)
  undone and reaches the binder - acceptable on a path that raises only on a bug.
- Announcements can repeat: a re-registration's "after" is taken in a later hold than its "before", and events in
  between announce for themselves; a transfer rollback or a Phase 4 pass with a missing contract provider can publish
  `valid` and then `gated` (p4:163-170). Listeners must be idempotent and read state, not assume it.
- A disposal drops the lineage from its Book's bucket (sb:899-900) before the index leaves the frame (sb:914-919,
  5387), so the Book is announced `(B, L, "removed")` and then the frame `(None, L, "removed")`; a transfer's
  source Book is announced `(B, L, "removed")` when its buckets drop the lineage (CONFLICT 7, settled).
- `unregister_conduit` announces nothing: it is the Book's teardown (sb:457-459), and the lineages the Book owns leave
  the frame through `unregister_index`, which announces `removed` (to confirm, choices).
- A lineage whose index is flagged `non_resolvable` keeps its spell-level reason open (its verdict stays unknown,
  rm:159-166), so it is never announced `validated` while it stays tracked.
- A retirement for a lineage no conduit tracks, a window call for a conduit with no bucket, and a close of a window
  not open change nothing. Before conjure the Book's flag is True from construction (sb:384); after teardown it is
  deleted (sb:948).
- The Book unregisters its conduit (sb:457-459) before it deletes the flag (sb:948). With the write under the lock no
  refresh can write a cleaned Book's flag; today the setter could run after `unregister_conduit` returned.
- In `register_index` the retirement's refresh reads the exclusion set before the index's capability is published
  (sss:496-499 before sss:515-518). The gate the same call publishes next (sss:526), or the republish when the flag
  changed while gated (sss:529-532), writes again from the new set; when neither publishes the flag did not change,
  so the two sets agree for that index.

## The Notch's Root-Level Mark and the Target Pass (the first draft's UNKNOWN 1, settled by reading)
- The notch keeps both marks (settled choice 13): `gated` at the spell and the root level for the promoted id in the
  Book's root conduit (sb:4686-4704). The root-level reason it opens is the open reason of the notch's
  `validation_required` incident; it closes when the version's full check publishes its root-level verdict.
- A direct meld publishes it. The gate reads the effective verdict - root level for a spell carrying a Phase-5 root
  blueprint for its current id, spell level otherwise (meld:1852-1875, scsys:673-684) - and on `unknown` or `gated`
  runs `Spellbook._run_resolution_phases_for_target_spell` under the spell's rebuild window and lock
  (meld:1368-1394; sb:9702-9732). That pass runs Phase 5 local and Phase 6 local for the target
  (scs:1729-1838, 2418-2476). Phase 5 local scopes the snapshot to the target and its dependency closure
  (cp5:222-262, 692-699) and recomputes the roots inside it (cp5:420-434), so the target - with no dependent inside
  its own closure - is a root: its blueprint is built and stored in `_entire_dag_blueprint_phase5` (cp5:707-724) and
  attached to the target alone (cp5:711-718). Phase 6 local hands those blueprints to the validator
  (p6:430-432, 494-504), which records a root-level verdict for every blueprint key (svs:188-196, 247-260): `valid`
  without error diagnostics, `invalid` with them; a visibility gap records `invalid` for the same keys (p6:464-474).
  The deferred lane runs the same full pass for a flagged spell with no Phase-5 root blueprint (meld:1142-1146).
- A conduit-wide pass (`validate_resolution()`, conjure) publishes root-level verdicts only for the structural roots
  of the Book's visible graph (cp5:519-561, rbb:83-106; svs:247-260), so it closes the notch's root-level reason of a
  version only when that version has no consumer; otherwise the incident waits for the direct meld or
  `validate_pending()` (architecture_patch.md, scope 4).
- The residual gap: CONFLICT 4 below.

## Invariants and Idempotency
1. A Book's flag is written only under the RiskManager lock, in the same lock hold as the reason change that called
   for it (the seeding of `register_conduit` writes once, at its end); two writes for one Book are serialized and
   the later is computed from the later state.
2. The flag is True exactly when one of its conduits' buckets holds an open window reason, a `spell:<id>` key, or a
   lineage key outside `non_resolvable_index_ids` (given the setter is the plain store).
3. A window reason closes only through `close_window_reason` with its own id, or with its bucket at
   `unregister_conduit` (teardown); `register_conduit` keeps it (architecture_patch.md, invariant 5).
4. A root-level key exists only after a published root-level verdict for it; registration, seeding and retirement
   never create one.
5. `validated` is announced for (B, L) only by a change after which L has no open reason in B and before which it had
   one, and L is still tracked in B; `removed` for (None, L) only for a `CLEANED` structural event, and for (B, L)
   only when `unregister_spell` leaves no bucket of B tracking L. Listeners are never called under the RiskManager
   lock, and a listener's error changes no reason or flag.
6. Idempotent: opening an open reason, closing a closed one, a second retirement, a second identical event and a
   second registration of one listener change nothing and announce nothing.
7. `dependents_of`, `owner_spellbook_id` and `lineage_has_open_reason` change nothing.
8. The warm meld path is untouched: meld reads only the flag (map B4).

## Explicit Non-Goals
- No change to what a check decides, to `_is_risky`, to the exclusion rule or to the meld readers.
- No owner or change id on structural or resolution reasons; windows are owned by their request id only.
- No fix for the pre-existing publication-order race (UNKNOWN 2).
- No change to the Spellbook wrappers' best-effort logging (sb:8135-8213) or to `_get_risk_manager` (sb:8093-8103).
- The notch's marks, the meld gate and `validate_pending()` are not changed here (Spellbook, meld and conduit
  patches).

## Validation Focus Points
- A spell-level `valid` leaves an open root-level reason for the same lineage open (fails today: one shared key).
- Window A open, window B opened and closed, A still holds the flag; A's close lowers it; a re-registration of the
  conduit keeps A.
- Two threads writing one Book's flag with the GIL off: the second write waits for the first (a setter that blocks on
  an event proves it) and the final flag equals the gate of the final sets.
- Settled: a Book with two buckets announces only when the last of them drops the lineage's reasons; a valid event
  for a lineage never open announces nothing; CLEANED announces `removed` with no Book; a raising listener is logged
  and the next one runs; a listener calling `open_window_reason` from another thread joins within a timeout.
- A retirement raises the flag of every Book whose conduit tracks the lineage, and announces nothing.
- `dependents_of` returns what `_mark_dependents_locked` would mark, seeds excluded, and marks nothing.
- A notched version's direct meld publishes its root-level verdict and its Book's flag drops (component, real frame).
- Each publisher site propagates a raising callback; seeding that raises leaves no bucket and the flag True.

## CONFLICT and UNKNOWN
- Settled by the owner (architecture_patch.md, 20:30Z): the first draft's CONFLICT 1 (the stored count) and 2 (the
  key wording) by scope 1; CONFLICT 3 (Phase 6's recorder swallowing) by scope 8 and settled choice 10, specified in
  component_patch_spell_compiler.md; CONFLICT 4 (the notch's root-level mark) by settled choice 13 - the remedy the
  first draft proposed is withdrawn.
- CONFLICT 4 (residual gap, automatic path): the gate returns before any pass when the verdict it reads is already
  `valid` (meld:1358-1359), and the deferred lane returns when the spell is not flagged (meld:1119-1130). A notched
  version therefore never publishes its root-level verdict at its direct meld when all of these hold: it carries no
  Phase-5 root blueprint for its current id, so the meld reads its spell level (meld:1872-1875, scsys:673-684); its
  spell-level verdict was published `valid` again by a consumer's target pass, which stamps every node of the
  consumer's closure (svs:247-255; scs:1926-1931); and `flag_dependencies_without_own_plan` did not flag it - it
  skips existing creations and a spell that already has a phase-11 plan or a published context (scs:1932-1944,
  1962-1974). Its
  `validation_required` incident then does not resolve automatically; `validate_pending()` must run the target pass
  whatever the verdicts read, or it stays open too. Reachability not probed.
- CONFLICT 7 (announcement order on a disposal), settled by melder_0 on 2026-12-15: a lineage leaving every bucket of
  a Book through `unregister_spell` is announced `(B, L, "removed")`, not `validated` (Lineage Settled; Edge).
- Choices confirmed by melder_0 (2026-12-15): `unregister_conduit` announces nothing; the settled test counts raw
  lineage reasons, without the non_resolvable exclusion; `dependents_of` leaves out indexes with no registered state.
- UNKNOWN 2 (pre-existing, unchanged): a publisher stores under its own lock and publishes after releasing it
  (ss:419-451, crs:311-325), and `_register_spell_risk` reads validities outside the RiskManager lock (rm:546-547),
  so two concurrent publications for one key can reach the RiskManager in the opposite order of their stores.
  Not probed.
- UNKNOWN 3: whether any path publishes a verdict for an old spell id of a removed lineage (C5 of the map); after
  this change it raises AttributeError into the publisher instead of being dropped.
- UNKNOWN 4: whether a window can be open across a `register_conduit` of the same conduit (`upgrade_to_normal`); the
  carry-over covers it either way. `lineage_has_open_reason` does not bear on it.
- UNKNOWN 5: the transfer's restore of a captured validity (tr:773-836) and the snapshot hydrate (snap:652-730)
  publish structural verdicts; not read here, so whether they publish under the registry lock is not verified.
- UNKNOWN 6: whether `_iter_spellbook_spells` can meet a concurrent mutation of the Book's maps with the GIL off; it
  takes no Book lock (sb:356, 374). After this change such an error propagates and the seeding fail-safe applies.
- UNKNOWN 10: the notch marks the Book's root conduit (sb:4692-4693); whether a meld through a lesser conduit
  resolves in the root conduit (`Meld._resolution_conduit_id`) was not read.
- UNKNOWN 11: `owner_spellbook_id` answers what `register_index` recorded; it records an owner only when its caller
  passes one (sss:501-508); whether every registration path does was not traced.
