# Architecture patch: side_findings_swallow_and_prune_2026_12_20

Ticket: https://github.com/Synaptic724/melder/issues/209 (correctness_defects), side findings of notes 7751959227
and 7810393574. The owner's direction of 2026-12-20: fix these three now, as one landing.

## Objective
1. `SpellSystemStates` swallows no error. Its `cleanup`, `set_risk_manager` and `drop_conduit_resolution_state`
   lose their nine `except Exception: pass` blocks: a child's failing cleanup or a failed RiskManager attach raises
   to the caller instead of vanishing. The blocks that wrapped plain `clear()` calls go with them.
2. `WeakConcurrentDict._prune_dead_locked` iterates a copy of its entries, as `_on_node_collected` already does, so
   an entry removed while it walks - a weakref callback re-entering the lock, a node's cleanup - no longer raises
   "dictionary changed size during iteration".
3. `Meld._refuse_open_late_bind`'s docstring stops saying the commit may refuse and undo a late bind: since #362
   (0.2.8328) the window compiles its late binds after the commit, and a failure leaves the spell bound and broken.

## Non-goals
- The three behaviours of note 7751959227 (a bind window's `success=False`, a failed late bind's frame signature
  claim, a disposed competing provider) and `Spellbook._get_risk_manager`: under discussion with the owner.
- The 38 `None` guards on `SpellSystemStates`' fields typed `Optional` but never `None`, and the 15 other `_dict`
  guards of `WeakConcurrentDict`: class-wide changes, outside this landing.

## Changed components
- DevOps Control Plane, Subcomponent SpellSystemStates Registry: its Failure Modes.
- The weak data structures (utilities) and the meld runtime's docstring: no contract change.

## Invariants
- `SpellSystemStates.cleanup` keeps its order and idempotence; a failure now stops it at the failing child and
  raises, as the existing `SpellSystemState` loop already did.
- `drop_conduit_resolution_state` still pops the state before cleaning it, so no lookup sees a half-cleaned state.

## Interface deltas
- None public. `cleanup`, `set_risk_manager` and `drop_conduit_resolution_state` raise a child's error.

## Migration order
1. Tests written to fail first. 2. The code. 3. The documents, the notch to 0.2.8343, the release note, the rebuild.

## Rollback
- Revert the commit; nothing persisted changes.

## Ticket coverage
| Patch section | Implementation | Validation |
| --- | --- | --- |
| Objective 1 | spell_system_states.py | a unit module pinning the three methods' propagation |
| Objective 2 | weak_concurrent_dict.py | a deterministic prune test; the heavy prune test asserts its threads |
| Objective 3 | meld.py docstring | none (docstring) |
