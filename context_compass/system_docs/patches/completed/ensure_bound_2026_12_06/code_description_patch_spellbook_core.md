# code_description_patch_spellbook_core

## Metadata
- Patch ID: ensure_bound_2026_12_06
- Component: Spellbook Core (Binding and Conjure)
- Status: implemented at 0.2.8325; merged into src_architecture, src_components,
  tests_architecture, tests_components and the source graph
- Owner: Mark (owner); executor melder_0 (synaptic_python_developer)
- Created: 2026-12-06T14:43:25Z
- Updated: 2026-12-06T15:01:03Z

## Trigger Justification
- Concurrency-sensitive: the method's promise - no window between the check and the bind - rests on the bind
  transaction's claims, not on a lock of its own.

## Control-Flow Description (Pseudocode Level)
1. `check_cleaned()`; then refuse a frame posture that refuses binding (`_bind_family_disabled_for_current_posture`),
   whether or not the target is registered.
2. `spell_id = self._bind.spell_id_for(spell)`: the id `bind` would give the target, from the Book's memoized
   digest, under the Bind's lock.
3. If `self._spell_id_registered(spell_id)`: return `(spell_id, False)` - no window, nothing staged. A registration
   leaves only through `cleanup_spell`, which no window orders, so this answer is as sound as one inside a window.
4. Open a bind window: `with self.transaction("bind")`. Admission waits for any other bind-family transaction of
   this Book (another thread's) to end - its exclusive claims are the Book's bind transaction-owner scope and, once
   conjured, its root conduit's scope. On a thread already inside a bind window of this Book it joins that window.
5. Test again inside the window: a bind of this Book may have landed since step 3. A hit returns `(spell_id, False)`.
6. Else return `(self.bind(spell=spell, ...), True)`. `bind` opens its own window, which joins this one, so its
   registration happens inside the same admitted window as step 5's test.
7. The window's exit commits: after conjure a late bind's Phases 1-4 run here and a refusal unwinds the bind and
   raises from `ensure_bound`, as from `bind`.

## Edge/Error and Rollback Semantics
- A target that cannot be registered (None, a primitive, a module, a Melder internal) is never registered, so steps
  3 and 5 miss and `bind` raises its own error.
- A hit in another Book or frame returns `(spell_id, False)`: the spell is registered where the regime counts it,
  and `find_spell_by_spell_id(spell_id)` tells the caller whether this Book owns it.
- `cleanup_spell` takes no transaction, so it can retire a hit right after the call returns; the answer is as of
  the test that decided it.
- Rollback: none needed for a hit; a refused late bind is unwound by the existing commit path.

## Invariants and Idempotency Expectations
- Steps 3 and 5 are True exactly when `bind` would raise `SpellIdCollisionError` at that moment (one test).
- Calling `ensure_bound` again for the same target returns `(spell_id, False)`: idempotent after the first bind.

## Explicit Non-Goals
- Ordering against binds of other Books; a binding comparison for a hit; a lock of its own.

## Validation Focus Points
- Racing threads on one Book: one True, all the same spell_id, none raises.
- A hit runs no bind hook (pre, activation or post) and leaves the Book's registries as they were.

## Context / Handoff Summary
- What changed: the change above with its tests, written failing first and passing with the GIL off
  (the Notes of #358).
- What remains: nothing in this patch.
- Next entrypoint: none (completed).
