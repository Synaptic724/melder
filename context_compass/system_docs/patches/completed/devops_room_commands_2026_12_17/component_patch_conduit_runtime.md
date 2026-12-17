# Component patch: Conduit Runtime (Normal and Lesser) - devops_room_commands_2026_12_17

Parent: architecture_patch.md (Objective 3). Ticket: https://github.com/Synaptic724/melder/issues/380.

## Component purpose and boundary

The runtime scope every user holds after conjure (src/melder/aether/conduit/conduit.py). This patch removes two
agent-only methods from its public surface; the incident read and the owed check MUST stay on Conduit, beside its
Meld and creation gate, as private methods the room's DevOps system calls
(component_patch_rift_devops_system.md).

## Before (0.2.8337)

- `Conduit.list_incidents(*, status=None) -> Tuple[IncidentRecord, ...]` (public, src/melder/aether/conduit/conduit.py
  7575-7638): refuses a bad `status` through `_incident_status_of`, then reads the frame's IncidentManager
  (`list_records(spellbook_id=self._spellbook._id, status=...)`).
- `Conduit.validate_pending(*, spell_ids=None) -> Tuple[str, ...]` (public, 7675-7778): refuses a bad `spell_ids`
  through `_check_pending_spell_ids`, returns `()` in an automatic frame, then checks the batch
  `_pending_validation_targets` selects, one creation-gate ticket per check, and raises one
  SpellbookValidationError naming every failure.

## After

- `Conduit._list_incidents(status: Optional[IncidentStatus]) -> Tuple[IncidentRecord, ...]` (internal): the read
  `list_incidents` did, after `check_cleaned()`; `status` is already a member or None.
- `Conduit._validate_pending(spell_ids: Optional[Sequence[str]]) -> Tuple[str, ...]` (internal): `validate_pending`'s
  body after its argument check - `check_cleaned()`, `()` in an automatic frame, the batch, the tickets, the
  aggregation, the passed ids. Its batch preface names `devops_list_incidents`.
- `_incident_status_of` and `_check_pending_spell_ids` leave Conduit for `RiftDevOpsSystem`, their refusals naming
  `devops_list_incidents(status=...)` and `devops_validate_pending(spell_ids=...)`.
- `_pending_validation_targets` is unchanged.
- The class docstring, `notch_spell`'s and the check's docstrings, and the texts outside Conduit that name the two
  methods - the meld gate's incident line (meld.py, `Meld` incident line and its docstring), the notch's and late
  bind's `validation_required` lines (spellbook.py), `_run_full_target_pass`' docstring, and the incident, record
  and change-record docstrings - name the room commands instead.

## Interface deltas

- Removed: `Conduit.list_incidents(*, status=None)` and `Conduit.validate_pending(*, spell_ids=None)` (0.2.8335,
  never released). Conduit MUST NOT keep a public alias of either.
- Internal: `_list_incidents(status)` and `_validate_pending(spell_ids)`; their arguments arrive checked.

## State and failure deltas

None. The same reads, the same refusals in the check (cleaned conduit, closed gate, late-bind refusal, dirty root),
the same SpellbookValidationError and the same returns; only the argument refusals move to the room's DevOps system.

## Dependency and ordering

`RiftDevOpsSystem` calls the two private methods after its argument checks; nothing else in src calls them.

## Unknowns and open decisions

None open: the removal is the owner's decision of 2026-12-16 (#380 note 7790925291).

## Validation expectations

- The behaviour tests of the two methods move to the private methods and keep their assertions.
- A test pins that Conduit no longer has `list_incidents` or `validate_pending`.
- The texts' tests read the new wording.
