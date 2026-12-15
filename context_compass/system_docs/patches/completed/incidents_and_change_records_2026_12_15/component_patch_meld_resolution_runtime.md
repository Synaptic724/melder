# component_patch: Meld Resolution Runtime (the gate's incident producers)

## Metadata
- Patch ID: incidents_and_change_records_2026_12_15
- Component: Meld Resolution Runtime - `Meld._ensure_lineage_resolvable`, `_refresh_stale_dependencies`,
  `_refresh_dependency_structure` and `_ensure_resolution_resolvable`, src/melder/aether/conduit/meld/meld.py
- Status: draft - written before the code; part of the one change at 0.2.8335
- Created: 2026-12-15, by a subagent of melder_0 (synaptic_python_developer, reduced onboarding); revised the same
  day to architecture_patch.md as rewritten at 2026-12-15T20:30Z (and its Scope 3 / Invariant 9 edit) and the API
  melder_0 fixed. Code read at melder 0.2.8334. Incident API: component_patch_devops_incidents.md; the producer
  protocol P and producers P3-P5: code_description_patch_incident_lifecycle.md.

## 1. Purpose and Boundary
- The gate runs only while the Book's flag is up or the spell owes deferred resolution (conduit_meld.py:594-598;
  `SpellSpaceMeld` calls the same method, spellspace_meld.py:531, grep). It reruns structure for an unknown or gated
  lineage and pins a broken one invalid, refreshes stale dependencies first, and reruns resolution for an unknown or
  gated verdict (meld.py:970-1062, 1334-1395, 1470-1530, 1734-1799).
- This patch makes its three failure paths producers (Scope 7): P3, its own structural rerun pins the spell; P4, a
  dependency's refresh pins the dependency; P5, the full check fails at resolution, which is how a direct meld turns a
  `validation_required` incident into `spell_broken` (Scope 3-4). Each opens, refreshes or converts the root, names
  its affected dependents, and raises today's error with a first line naming the incident. No gate decision changes;
  meld never reads an incident; the warm path writes nothing: the warm door serves from its cache without the gate
  while the flag is down (conduit_meld.py:456-471), and every write follows a failed check.
- The late-bind refusal (meld.py:1575-1630) is unchanged: naming its window is out of this change (U8 closed, not
  done).

## 2. Before and After

### Before
- P3: under the spell's rebuild window and lock, `run_structural_phases(self._spellbook, spell)`; a broken spell is
  pinned invalid when its state exists and `SpellbookValidationError([spell])` is raised; a spell still not valid
  after the rerun raises the same error without a pin (meld.py:1033-1050).
- P4: `_refresh_stale_dependencies(spell)` walks the planned dependencies and refreshes a stale one
  (meld.py:1470-1530, call at 1528-1529); `_refresh_dependency_structure(dependency)` reruns it with its own Book under
  its window and lock, pins a broken one invalid and raises `SpellbookValidationError([dependency])`
  (meld.py:1734-1799, pin at 1786-1789). Reached from the gate (1029-1031) and the deferred lane (1118-1122).
- P5: for an unknown or gated verdict, `_ensure_resolution_resolvable` runs the target pass under the window and lock
  (meld.py:1368-1392). The pass raises `SpellbookValidationError([target], system_diagnostics=<the conduit's recorded
  diagnostics>)` when the conduit's resolution has an ERROR after its foundational phases
  (spellbook_creation_system.py:1778-1799); after a pass that returns, a verdict still not valid raises
  `SpellbookValidationError([spell])` (meld.py:1394) - for example after a visibility failure, which records invalid
  verdicts and an ERROR diagnostic (spellbook_creation_system.py:1815-1830, 2606-2665).
- Hard blocks rerun nothing: an invalid, disabled or CLEANED lineage (meld.py:1319-1327) or verdict
  (meld.py:1361-1366, 1377-1382).
- Nothing under src/melder/aether/conduit/meld/ touches incidents (grep).

### After
- New private helper `_report_broken_spell(broken, *, consumer, failure_code, resolution_conduit_id, error) ->
  SpellbookValidationError`, with a rich docstring. In a dynamic Meld (`self._dynamic_environment`, meld.py:292) it
  runs the producer protocol (lifecycle P), and for P5 it reads the conduit's recorded diagnostics itself, inside
  its best-effort block, so a read that fails is a note and never replaces the check's error (melder_0's review,
  2026-12-15):
  1. `states = broken._spell_system_states`; the pin - P5: this Meld's Book, where the failed resolution's verdict
     and its reason live (a borrower's for a borrowed spell); P3 and P4: `states.owner_spellbook_id(lineage)`, or
     the reported spell's own Book when the registry records none (melder_0's rulings of 2026-12-15).
  2. The dependent pairs: `states.dependents_of((lineage,))`, plus the consumer's lineage for P4 (Scope 7), each
     paired with its owner Book (the pinned Book when none is recorded) and kept only when
     `risk_manager.lineage_has_open_reason(that Book, that lineage)` is True.
  3. `incident_id = incident_manager.open_broken_spell_incident(spellbook_id=book, spell_index_id=lineage,
     spell_id, spell_name, summary, root cause = IncidentManager.root_cause_of(broken, diagnostics=diagnostics,
     failure_code=failure_code), change_id=None, found_by=IncidentManager.FOUND_BY_MELD,
     conduit_ids=(self._conduit_id,) when it is set (meld.py:288), dependents=pairs)`.
  4. The post-open check: `if not risk_manager.lineage_has_open_reason(book, lineage):
     incident_manager.on_lineage_settled(book, lineage, RiskManager.LINEAGE_SETTLED_VALIDATED)`.
  Then it builds the error the site raises today with a one-line `preface` naming the incident and its Book
  (spellbook_validation_error.py:155-197). Steps 1-4 sit in one documented best-effort broad `except` (Invariant 9):
  on a failure the error is built without the incident line and carries the note "The incident for '<Name>'
  (spell_id <id>) could not be recorded: <type>: <message>". In an automatic Meld it builds today's error
  unchanged and reads nothing. It returns the error; the
  site raises it.
- The managers are reached as `self._spellbook._aetheric_frame.dev_ops_manager.incident_manager` and
  `.risk_manager` (spellbook.py:314; aetheric_frame.py:539-553; dev_ops_manager.py:221-266), on failure paths only.
- P3 (meld.py:1042-1046): inside the same `with` block, after the pin (only when the state existed, as the pin):
  `raise self._report_broken_spell(spell, consumer=None, failure_code=None, diagnostics=(), error=None)`.
- P4: `_refresh_dependency_structure(dependency, consumer)`, the consumer being the melded spell the walk started
  from (`spell` of `_refresh_stale_dependencies`). After the pin (meld.py:1786-1789):
  `raise self._report_broken_spell(dependency, consumer=consumer, failure_code=None, diagnostics=(), error=None)`.
- P5, both shapes, with `failure_code=IncidentManager.CAUSE_RESOLUTION_NOT_VALID` and `diagnostics` = the
  resolution conduit's `list_diagnostics()` (conduit_resolution_state.py:678-690; `()` when it has no state):
  - the pass raises (meld.py:1387): `except SpellbookValidationError as error: raise self._report_broken_spell(spell,
    consumer=None, ..., error=error) from error`. The helper rebuilds the error from `error.broken_spells` with the
    same diagnostics and the preface, as the notch rebuilds its report (spellbook.py:4447-4450).
  - the verdict is not valid after the pass (meld.py:1394): `raise self._report_broken_spell(spell, consumer=None,
    ..., error=None)`; the report stays `[spell]` without diagnostics, as today - the diagnostics name the cause only.
  - the deferred lane's full pass failing - its own target pass (meld.py:1142-1146, 1190-1212) or the pass's raise
    (spellbook_creation_system.py:1786-1799) reached from there - is reported the same way, in both shapes (U25,
    settled by melder_0, 2026-12-15).
  - C4, settled by melder_0 (2026-12-15) within settled choice 6: when every ERROR diagnostic naming the target is a
    restating code (`broken_spell_in_dag`, `root_not_viable`, spellbook_validation_error.py:142) - it fails only
    because a dependency is broken - P5 opens nothing and the error is raised as today; the broken dependency's own
    incident explains it.
- New `_run_full_target_pass(spell) -> None`, for `Conduit.validate_pending` only: the full target pass whatever
  verdicts it reads. RuntimeError when the Meld has no resolution conduit id or the spell no Book (as
  meld.py:1132-1140); under `self._rebuild_window(spell)` and `spell._lock` - the order every producer takes -
  `spell._spellbook._run_resolution_phases_for_target_spell(self._resolution_conduit_id, spell)`
  (spellbook.py:9702-9731), its SpellbookValidationError reported as P5's first shape; then the effective verdict
  (`_get_resolution_validity`, meld.py:1852-1875) not valid is reported as P5's second shape. It changes no
  `resolution_required` or `resolution_complete` flag (the deferred lane owns them, meld.py:1152-1160).
- Known limit, the automatic path's gap: a direct meld cannot clear one narrow case. The version has no Phase-5 root
  blueprint of its own, so the gate reads its spell-level verdict (meld.py:1869-1875); a consumer's target pass has
  stamped that verdict valid with every node of its index (spell_system_validation_system.py:247-255); the
  dependency flagging skipped the version because it already has a plan or a published context
  (spellbook_creation_system.py:1932-1944, 1962-1977). The gate then returns at meld.py:1358-1359 and the deferred
  lane at meld.py:1119-1130, and the root-level verdict the notch gated (spellbook.py:4700-4704) is never published
  again: its root-level reason stays open, the lineage never settles, and the `validation_required` incident stays
  open until `validate_pending()` runs the pass above.
- Summaries (the incident) and prefaces (the error), one line each:
  - P3: "'<name>' (spell_id <id>) failed its structural check at a meld; it stays broken until its cause is fixed
    and a check passes - after a fix that does not re-gate it (such as disposing one of two competing providers),
    run validate_resolution()." Preface: "'<name>' (spell_id <id>) failed its structural check at this meld;
    incident <inc-N> is open for it on Spellbook <book id> (Conduit.list_incidents())."
  - P4: summary "'<dep>' (spell_id <id>) failed its structural check while a meld of '<consumer>' refreshed it;
    <the same tail>". Preface: "Cannot meld '<consumer>': its dependency '<dep>' (spell_id <id>) failed its
    structural check; incident <inc-N> is open for it on Spellbook <book id> (Conduit.list_incidents())."
  - P5: summary "'<name>' (spell_id <id>) failed its full check at a meld: its resolution for conduit <id> is not
    valid; <the same tail>". Preface: "'<name>' (spell_id <id>) failed its full check at this meld; incident <inc-N>
    is open for it on Spellbook <book id> (Conduit.list_incidents())."
  The tail is Settled Choice 11's: the summary says a fix that does not re-gate the spell needs
  `validate_resolution()`.
- P3 and P4 are pinned to the lineage's owner Book (Scope 3): a borrowed dependency's goes to its lender's Book,
  which a borrower's `list_incidents()` does not list. P5 is pinned to this Meld's Book (melder_0's ruling of
  2026-12-15): a resolution verdict belongs to one conduit, so a borrower's failed full check of a lender's spell is
  recorded - and listed - in the borrower's Book, where the reason holding its flag up lives; pinned to the lender,
  the post-open check would settle it at once. The preface names the Book.
- Where no incident opens the message stays as it is: the not-valid branches without a pin (meld.py:1048-1050,
  1790-1791), the hard blocks, the late-bind refusal, a P5 failure that only restates a broken dependency (C4), and
  every path of an automatic Meld.
- A passing check resolves: the rerun's Phase 4 publishes valid (compiler_phase_4.py:163-177), the target pass
  publishes the conduit verdicts (flag_paths_map_0_2_8334.md V3, not re-read here), the RiskManager announces the
  lineage settled in its Book, and the IncidentManager resolves its incidents (lifecycle S). Meld calls nothing.
- Meld never reads an incident: the only incident datum it holds is the id its own call returned, for the preface.

## 3. Interface Deltas
- No public meld API changes; every change is internal to `Meld` and shared by `ConduitMeld` and `SpellSpaceMeld`.
- `_refresh_dependency_structure(self, dependency: Spell, consumer: Spell) -> None` (was `(self, dependency)`).
- New `_report_broken_spell(self, broken: Spell, *, consumer: Optional[Spell], failure_code: Optional[str],
  resolution_conduit_id: Optional[str], error: Optional[SpellbookValidationError]) -> SpellbookValidationError`.
- New `_run_full_target_pass(self, spell: Spell) -> None`, called by `Conduit.validate_pending` with the conduit's
  creation-gate ticket held, after the gate's own calls.
- Error text: the P3, P4 and P5 SpellbookValidationErrors of a dynamic frame gain a first line; the report follows
  unchanged, its own first line second. Exception types are unchanged.

## 4. State and Lifecycle Deltas
- No new field and no new lock on `Meld`. The incident calls run while the gate holds the spell's window and lock (P3,
  P5's first shape) or the dependency's (P4), or none (P5's second shape); the IncidentManager's lock is a leaf and
  the RiskManager reads take its own lock only, so no order changes.

## 5. Failure Mode Deltas
- P3, P4 and P5 raise SpellbookValidationError as before, with the incident's first line in a dynamic frame.
- Recording is best-effort (Invariant 9): a failure of steps 1-4 becomes a note on the raised error, which then has
  no incident line; nothing is swallowed.

## 6. Dependency and Ordering Constraints
- On the IncidentManager API (component_patch_devops_incidents.md), and on the DevOps Control Plane patch for
  `RiskManager.lineage_has_open_reason`, `LINEAGE_SETTLED_VALIDATED`, `SpellSystemStates.dependents_of` and
  `owner_spellbook_id` (names fixed by melder_0).
- Order of work: the APIs first, then these call sites.

## 7. Validation Expectations
Failing first, every run with the GIL off (`.venv_new/Scripts/python.exe -X gil=0 -m pytest <files> -q`). Not run.
- Component, tests/component/melder/aether/conduit/: a dynamic Book whose spell is gated by a change and broken - the
  meld's error's first line names an incident that `list_incidents()` returns (`spell_broken`, found_by "meld", no
  change id); a second meld hits the hard block and leaves the count at 1; a re-gating change that does not fix it,
  then a meld, refreshes it to 2; a fix and a passing meld resolve it `validated`, and its dependents with it.
- P4: the dependency's root names the gated consumer among its dependents; a consumer with no open reason in its Book
  is not named.
- P5: a `validation_required` version whose full check fails at resolution converts into `spell_broken` with its
  change id kept; both shapes (the pass raising, the verdict not valid) name the incident; the visibility shape takes
  its root cause from the recorded `visibility_gap_dependency_filtered` diagnostic.
- The narrow case above, reproduced: a direct meld leaves the `validation_required` incident open (the known limit,
  pinned as a test), and `validate_pending()`, through `_run_full_target_pass`, settles it.
- An automatic frame: the same failures raise today's errors and open nothing.
- A recording failure (a stubbed IncidentManager raising): the error is today's, with the note.
- The warm meld path makes no manager call (flag down, served from the door) and is measured with the patch's
  warm-meld numbers (architecture_patch.md, Risks).
- Tests that match the first line of these errors change with them.

## 8. Unknowns and Open Decisions
- C4 (lifecycle), settled by melder_0 (2026-12-15): P5 opens nothing for a failure that only restates a broken
  dependency, so a dependent is never converted into a root by its root's breakage.
- U25 (lifecycle), settled by melder_0 (2026-12-15): the deferred lane's full-check failure is a P5 site.
- Known limit (above): in one narrow case only `validate_pending()` clears a notched version's incident.
- U12 (component_patch_devops_incidents.md): the managers are reached through the plane lock.
- U13: the dynamic check makes "no incident in an automatic frame" hold by construction; unreachability is by reading.
- U8 closed, not done: the late-bind refusal does not name its window.
