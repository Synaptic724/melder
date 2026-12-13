# architecture_patch

## Metadata
- Patch ID: transfer_rollback_reports_2026_12_12
- Status: draft - written before the code; implementation follows on epic #209 (C11)
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-12T14:33:11Z
- Updated: 2026-12-13T08:56:19Z (the owner's go of 2026-12-13: the disable undo step and `cleanup_spell(spell_id=)`)

## Patch Scope and Non-Goals
- One change, one notch (0.2.8332), C11 of epic #209; the owner's go of 2026-12-12 on option (1) of the
  DECISION_REQUEST note of that day: a failed ownership transfer's rollback stays best-effort, but it stops throwing
  its failures away.
  - `TransferOfOwnership._rollback` runs every undo step as before and returns, instead of dropping, each one that
    raised; the cluster-share restore it runs last is reported the same way.
  - The undo helpers that swallowed their own errors raise them instead, after doing what they still can:
    `_rollback_inactive_members` moves every parked member back it can and names the ones it could not;
    `_rollback_creations_move` restores the source's entries even when taking them out of the target store failed;
    `_restore_contract_entry`, `_restore_contract_entry_with_fallback` and `_restore_cluster_shares` raise what they
    could not restore; `_rollback_spellbook_move` lets its owner-id write fail loudly.
  - After the rollback, `execute` checks which of the index's versions the target Book still owns. When an undo step
    failed or a version stayed behind, it logs at ERROR, adds a note to the error it re-raises (same exception, same
    type) and records the transfer's incident at critical severity when a version stayed behind, with the failures,
    the versions left behind and, for a parked version, the repair (`cleanup_spell(spell_id=...)` through the
    target conduit).
  - Added 2026-12-13 on the owner's go of that day, after the code had surfaced it: the undo step
    `_mark_lineage_disabled` registers no longer writes to a lineage state the flip retired. The flip unregisters
    the index from the source's SpellSystemStates, which cleans the removed state, so on every transfer that failed
    after the flip the step raised AttributeError and the old `_rollback` dropped it; under this patch's reporting it
    would mark every such rollback incomplete. The step (`_restore_disabled_validity`) skips a cleaned state and
    restores a live one; the index ends gated either way, through `_lift_disable(gated=True)` right after.
  - Added 2026-12-13 on the owner's go of that day: `Conduit.cleanup_spell` - the call the repair names - takes the
    version as `spell=` (its Spell object) or as `spell_id=`, exactly one, resolved and refused as the index moves
    and the notch resolve theirs (`Conduit._check_spell_argument`, `Conduit._owned_spell_by_id`); its docstring says
    so and the parameter is typed `Spell`. A spell_id given as `spell` raised a bare AttributeError until now; it
    raises TypeError naming `spell_id=`.
- Non-goals: the forward steps' own best-effort skips (`_move_creations`, `_teardown_creations`,
  `_unshare_everywhere`, `_repoint_borrowers`, `_transfer_owned_dependencies`, `_snapshot_cluster_shares`,
  `_record_change_intent`) are unchanged; `_lift_disable` (also on the success path) is unchanged; the unused
  `_rollback_move_creation` is unchanged; nothing changes when the transfer succeeds or its rollback completes, except
  two new, empty incident detail keys; no new lock; no new exception type; the ward still does not clean the
  transfer helper (found in passing, outside C11). `Spellbook.cleanup_spell` keeps `spell=` alone; the shared
  argument check is not widened, so an argument that is neither a Spell nor a str fails at `cleanup_spell` as it
  fails at the sibling verbs; the docs/ pages' `cleanup_spell(spell=...)` examples stay valid and unchanged.

## Changed-Components Matrix
| component | change_type | rationale | depends_on |
|---|---|---|---|
| ConduitWard and Contracts (Ownership Transfer) | modify | the transfer's failure path reports what its rollback could not undo | DevOps Control Plane (IncidentManager, unchanged) |
| Conduit Runtime (public facade) | modify | `cleanup_spell` takes `spell_id=`, as the index moves and the notch do, so the repair can name the spell_id the incident lists | Spellbook Core (`_get_owned_spell`, unchanged) |

## Interface and Boundary Deltas
- Public API: no signature change. Behaviour of a FAILED `Conduit.transfer_spell_ownership`: the re-raised error is
  the same object and type; when its rollback was incomplete it carries a note (`__notes__`) naming the undo steps
  that failed and the versions left in the target Book. The `ownership_transfer_failed` incident gains
  `details["rollback_failures"]` (list of str) and `details["left_in_target"]` (list of {"spell_id", "state"}),
  empty when the rollback completed; when a version stayed behind its severity is critical (else error, as before),
  its summary says the rollback was incomplete and `details["repair"]` names the repair for parked versions:
  `cleanup_spell(spell_id=<its spell_id>)` through the target conduit.
- Public API: `Conduit.cleanup_spell(*, spell: Optional[Spell] = None, spell_id: Optional[str] = None) -> None` (was
  `spell: Any`, required). Exactly one; ValueError for both, neither, or a spell_id this conduit's Spellbook does not
  own; TypeError for a spell_id that is not a str, or a str given as `spell`. Every call by `spell=` behaves as before.
- Internal: `TransferOfOwnership._rollback() -> List[str]` (was None); a `_logger` slot (the source conduit's
  SafeLogger, borrowed); new helpers `_describe_rollback_step`, `_versions_left_in_target`,
  `_report_incomplete_rollback`, `_restore_disabled_validity`; `_record_incident` takes the rollback report.

## Cross-Component Invariants
- A failed transfer re-raises its original error, always; nothing in the reporting replaces it (the log line and the
  incident are best-effort, a failure of either becoming one more note; the note itself is a str added to the error).
- Every registered undo step still runs, newest first, whatever the steps before it raised.
- A rollback that completes reports nothing new: no log line, no note, severity error, empty detail lists.

## Migration and Rollout Order
1. This patch and its consumption mapping on #209 (before any code).
2. Failing-first tests, the GIL off: component - a failed transfer whose rollback cannot move one of three parked
   versions back moves the other two back; its error carries a note naming the version left behind; its incident is
   critical with the failure, the version and the repair; it logs at ERROR; a completed rollback reports nothing new.
   Unit - `_rollback` returns each failing step; the restore helpers raise what they could not restore. The unit
   tests that pinned the swallowing are rewritten to the new contract. Added 2026-12-13: a unit test of the disable
   undo step on a live and on a retired state; component tests of `cleanup_spell(spell_id=...)` - a parked and an
   active sole version retired by spell_id, the argument refusals with nothing changed - and of the repair naming
   the stranded version's spell_id, which retires it and keeps the source's lineage alive.
3. The change in transfer_of_ownership.py and in conduit.py.
4. The C11 probe re-run; the transfer suites, then the full suite once.
5. src_architecture, src_components, tests_components, the source graph, the release note, notch 0.2.8332; assets and
   bundles rebuilt last.

## Rollback Constraints
- Nothing persisted or recorded changes shape beyond two additive incident detail keys; reverting the commit restores
  the silent rollback.

## Risks and Unknowns
- A test double whose restore raises AttributeError still reaches the fallback ward; any other error now reaches
  `_rollback`'s report instead of vanishing.
- The repair named for a stranded ACTIVE version is left out: only the parked case is verified (the C11 probe).

## Ticket Coverage Matrix
| requirement (C11; the owner's go of 2026-12-12) | patch section | validation |
|---|---|---|
| every undo failure is kept, not dropped | Scope; code description | unit: `_rollback` returns each failing step |
| every parked member that can go back goes back | Scope | component: three parked, the middle one fails, two go back |
| the caller sees the incomplete rollback | Interface deltas | component: the note names the version left behind |
| an incident an agent can act on | Interface deltas | component: critical, failures, versions, repair |
| logged at ERROR | Interface deltas | component: one ERROR line naming the version |
| nothing new when the rollback completes | Invariants | component: control case |
| no false report from the disable undo (2026-12-13) | Scope | unit: live state restored, retired state skipped |
| `cleanup_spell` by spell_id (2026-12-13) | Interface deltas | component: retire by spell_id; refusals change nothing |
| the repair works as named (2026-12-13) | Interface deltas | component: the stranded version retired by its spell_id |
