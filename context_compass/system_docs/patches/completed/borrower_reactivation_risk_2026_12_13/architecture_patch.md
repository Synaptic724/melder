# architecture_patch

## Metadata
- Patch ID: borrower_reactivation_risk_2026_12_13
- Status: draft - written before the code; implementation follows on epic #209 (C9)
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-13T11:30:00Z

## Patch Scope and Non-Goals
- One change, one notch (0.2.8333), C9 of epic #209; the owner's go of 2026-12-13 on option (1) of the
  DECISION_REQUEST note of that day.
- The defect: after a lender notches to a version it staged after conjure and never melded, an index-link or
  version-grant borrower's meld of that version raises RuntimeError "Cannot build CreationContext before
  spell_codegen_creation exists. ..." in every meld form, until the lender melds it. The notch's own check compiled the
  version through Phase 4 only; Phases 5-11 run at a version's first meld, inside the meld-time validation gate, and a
  meld enters that gate only while its Book's validation-required flag is up. The lender's notch keeps the lender's
  flag up (`Spellbook._apply_notch` registers the promoted version with the RiskManager and writes the lender
  conduit's verdict for it `gated`). The borrower's fan-out step that makes its parked copy active
  (`Spellbook._reactivate_contracted_spell`) registers nothing, while a borrower's first copy
  (`_add_contracted_spell`) is registered, so the borrower's flag stays down once the notch's check leaves the index
  structurally valid. Measured on 0.2.8332, the GIL off (#209's MEASURE note of 2026-12-13).
- The fix: `_reactivate_contracted_spell` registers the copy it makes active with the RiskManager for its Book's root
  conduit once the Book is conjured, as `_add_contracted_spell` does. The RiskManager then reads that conduit's
  verdict for the version - `unknown` for one it never compiled, since `register_index` retires every verdict held for
  a version id it publishes - so the Book flag goes up and the borrower's next meld compiles the version through the
  gate, as the lender's does.
- Non-goals: no change to the meld path, the gate, the RiskManager, the notch's lender side, `_add_contracted_spell`,
  the park step (`_deactivate_contracted_spell`) or the waiting-consumer gap of #210 (C14). No new lock, no new
  exception, no public API change. No code description patch: one registration call, mirroring an existing sibling,
  with no new control flow, error semantics or lock.

## Changed-Components Matrix
| component | change_type | rationale | depends_on |
|---|---|---|---|
| Spellbook Core (the borrower's contracted maps) | modify | a reactivated borrowed copy is registered with the RiskManager, as a first copy is | DevOps Control Plane (RiskManager, unchanged) |

## Interface and Boundary Deltas
- Public API: none. Behaviour: a borrower's meld of the version its lender notched to - one staged after conjure and
  never melded - compiles it through the meld-time gate and builds it, where it raised RuntimeError.
- Internal: `Spellbook._reactivate_contracted_spell` calls `_register_spell_with_risk_manager(self._conduit._id,
  spell)` after the lock, when conjured; the `register_index` docstring's note that a reactivated borrower copy is
  never re-registered is corrected.

## Cross-Component Invariants
- After any change of a conjured borrower Book's active borrowed copy - a first copy or a reactivation - the
  RiskManager tracks that copy's index for the Book's root conduit with the conduit's verdict for the version now
  active, so the Book's validation flag stays up while that verdict is not `valid`.

## Migration and Rollout Order
1. This patch and its consumption mapping on #209 (before any code).
2. Failing-first component tests, the GIL off: after the lender's notch to a version staged after conjure, the
   borrower's meld builds it by spell_id, class, name and index id (index link), and by spell_id after a version grant
   of the parked version; a later meld builds it again.
3. The change in spellbook.py (and the `register_index` docstring in spell_system_states.py).
4. The C9 probes re-run; the notch, contract and RiskManager suites, then the full suite once.
5. src_architecture, src_components (with the stale step 5 of the notch flow), tests_components, the source graph,
   the release note, notch 0.2.8333; assets and bundles rebuilt last.

## Rollback Constraints
- Nothing persisted changes; reverting the commit restores the borrower's RuntimeError.

## Risks and Unknowns
- A reactivated copy whose verdict in the borrower's conduit is already `valid` raises no flag, as before; the
  notch's `register_index` retires verdicts for the incoming version id, so a notch leaves at most `unknown` there.

## Ticket Coverage Matrix
| requirement (C9; the owner's go of 2026-12-13) | patch section | validation |
|---|---|---|
| the borrower follows its lender's notch through the gate | Scope | component: each meld form builds the version |
| a version grant reactivated by the notch too | Scope | component: the grant case builds the version |
| no new mechanism | Non-goals | the diff: one call in `_reactivate_contracted_spell` |
