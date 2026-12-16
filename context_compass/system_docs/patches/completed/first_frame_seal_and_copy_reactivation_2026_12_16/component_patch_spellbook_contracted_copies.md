# Component patch: Spellbook Core, contracted copies (C14 of #209)

Patch: first_frame_seal_and_copy_reactivation_2026_12_16 (architecture_patch.md, Objective 2 and invariant 2).

## Before

`Spellbook._reactivate_contracted_spell(conduit_id, spell)` (src/melder/aether/spellbook/spellbook.py:1937-2030), the
path `_activate_contract_spell` and `_ensure_contracted_active` take for a parked copy - a lender's notch fan-out, and
its undo: under the Book lock it moves the parked copy back into the three active contracted maps and the spell-id pool;
after the lock, once conjured, it marks the Book's SpellContract consumers of the copy's binding key (rule 2) and
registers the copy with the RiskManager (C9, 0.2.8333). It announces nothing to the collection-dependent watchers.

`Spellbook._add_contracted_spell(spell, conduit_id)` (spellbook.py:3527-3608), for a copy the Book did not hold, does
announce: once conjured, `_mark_collection_dependents_dirty({frame_key})`, with the copy's type key added for a framed
copy (`CompilerPhase3._hidden_type_key`), then the rule-2 mark, the staged-key refresh and the RiskManager registration.

A consumer whose provider copy was parked is refused at its next meld (rule 2 reached it); Phase 4's refusal leaves it
watched under the dependency's frame key rather than as a contract consumer of the copy, so the reactivation's rule-2
mark misses it and it keeps its refusal.

## After

`_reactivate_contracted_spell` reads the copy's frame key (`spell.key[0]`) and type key
(`CompilerPhase3._hidden_type_key(spell)`) beside the binding key, before it takes the Book lock (they read the
spell's bind-time key, which the reactivation does not change), and after the lock, once conjured, announces them
with `_mark_collection_dependents_dirty` before the rule-2 mark - the order `_add_contracted_spell` uses. The
RiskManager registration follows as before.

## Interface deltas

None. Docstring: `_reactivate_contracted_spell`'s Contract gains the announcement (C14 of #209, 0.2.8336), with what it
fixes.

## State and failure deltas

- Collection-dependent consumers of the copy's keys are marked dirty on a reactivation, as on an add.
- A failure of the announcement is logged by `_mark_collection_dependents_dirty` and propagates, the reactivation kept
  published - the add path's behaviour.

## Dependency and ordering

- The announcement runs with the Book lock released and takes only the registry lock (unchanged lock order).
- Order after the lock: the collection announcement, the rule-2 contract mark, the RiskManager registration.
- Before conjure nothing is announced (conjure runs phases 1-4 for every spell).

## Validation expectations

- Unit (tests/unit/melder/spellbook/test_spellbook.py): once conjured, a reactivation announces exactly the keys an add
  of the same copy announces, with the Book lock free; before conjure it announces nothing.
- Component (a new file under tests/component/melder/aether/conduit/): a borrower granted one version of a lender's
  index; the lender notches away (the copy parks; the borrower's consumer is refused, UnresolvedInputError) and back;
  the consumer's next meld resolves the reactivated copy.
